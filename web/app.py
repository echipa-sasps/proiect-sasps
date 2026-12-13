import secrets
import sqlite3
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from baseline.catalog import BaselineCatalog
from catalog.contract import CatalogError
from web.laboratory import Laboratory, OPERATIONS, SIZES
from web.results import load_summaries


def create_app(database: Path, *, catalog_factory=BaselineCatalog, registry=None,
               summary_paths=None) -> Flask:
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=16_384)
    # O instanta comuna permite ulterior refolosirea aceluiasi cache intre cereri.
    app.extensions["catalog"] = catalog_factory(Path(database))
    app.extensions["laboratory"] = Laboratory(Path(database), registry)

    def check_token():
        token = session.get("csrf_token")
        if not token or not secrets.compare_digest(token, request.form.get("csrf_token", "")):
            abort(400, description="Formularul a expirat. Reîncarcă pagina și încearcă din nou.")

    def catalog():
        return app.extensions["catalog"]

    @app.context_processor
    def template_context():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(32)
        return {"csrf_token": session["csrf_token"]}

    @app.get("/")
    def index():
        query = request.args.get("q", "").strip()
        search_field = request.args.get("field", "title")
        if search_field not in {"title", "author"}:
            abort(400, description="Câmp de căutare invalid")
        supports_author = callable(getattr(catalog(), "search_by_author", None))
        if search_field == "author" and not supports_author:
            abort(400, description="Căutarea după autor nu este implementată pentru această variantă")
        status = request.args.get("status", "all")
        if status not in {"all", "available", "borrowed"}:
            status = "all"
        try:
            page = max(1, int(request.args.get("page", "1")))
        except ValueError:
            page = 1
        if search_field == "author":
            books = catalog().search_by_author(query)
        else:
            books = catalog().search_books(query) if query else catalog().list_books()
        total = len(books)
        available = sum(book.available for book in books)
        if status != "all":
            books = [book for book in books if book.available == (status == "available")]
        count = len(books)
        pages = max(1, (count + 7) // 8)
        page = min(page, pages)
        start = (page - 1) * 8
        return render_template(
            "index.html", books=books[start:start + 8], query=query, status=status,
            total=total, available=available, count=count, page=page, pages=pages,
            start=start + 1 if count else 0, end=min(start + 8, count),
            search_field=search_field, supports_author=supports_author,
        )

    @app.get("/carti/<int:book_id>")
    def detail(book_id):
        book = catalog().get_book(book_id)
        if book is None:
            abort(404)
        return render_template("detail.html", book=book)

    @app.post("/carti/<int:book_id>/<action>")
    def change_status(book_id, action):
        check_token()
        if action not in {"imprumuta", "returneaza"}:
            abort(404)
        try:
            operation = catalog().borrow_book if action == "imprumuta" else catalog().return_book
            operation(book_id)
            flash("Cartea a fost împrumutată." if action == "imprumuta"
                  else "Cartea a fost returnată. Mulțumim!", "success")
        except CatalogError:
            flash("Operația nu a putut fi efectuată. Verifică disponibilitatea cărții.", "error")
        if request.form.get("view") == "detail":
            return redirect(url_for("detail", book_id=book_id), code=303)
        # Redirectul este construit intern, pastrand cautarea si pagina curente.
        return redirect(url_for("index", q=request.form.get("q", ""),
                                status=request.form.get("status", "all"),
                                page=request.form.get("page", "1"),
                                field=request.form.get("field", "title")), code=303)

    @app.route("/laborator", methods=["GET", "POST"])
    def laboratory():
        if request.method == "POST":
            check_token()
        if "lab_id" not in session:
            session["lab_id"] = secrets.token_hex(24)
        lab = app.extensions["laboratory"]
        response_status = 200
        with lab.access(session["lab_id"]) as workspace:
            try:
                if request.method == "POST":
                    command = request.form.get("command", "")
                    if command == "select":
                        workspace.select(request.form.get("variant", ""))
                    elif command == "run":
                        book_id = int(request.form.get("book_id", "1"))
                        if not 1 <= book_id <= 2**63 - 1:
                            raise ValueError("ID-ul cărții trebuie să fie un întreg pozitiv valid")
                        workspace.comparison = []
                        workspace.last = None
                        workspace.run(request.form.get("operation", ""),
                                      query=request.form.get("query", workspace.form["query"]),
                                      book_id=book_id)
                    elif command == "compare":
                        book_id = int(request.form.get("book_id", "1"))
                        if not 1 <= book_id <= 2**63 - 1:
                            raise ValueError("ID-ul cărții trebuie să fie un întreg pozitiv valid")
                        workspace.last = None
                        workspace.comparison = []
                        workspace.compare(request.form.get("scenario", ""), book_id=book_id,
                                          warm=request.form.get("warm") == "yes")
                    elif command == "reset":
                        workspace.reset(int(request.form.get("size", "0")))
                        flash("Demonstrația a fost resetată. Toate variantele pornesc din aceleași date.", "success")
                    elif command in {"clear_cache", "reset_metrics"}:
                        getattr(workspace.current(), command)()
                        workspace.last = None
                        workspace.comparison = []
                        flash("Cache golit; datele și contoarele au fost păstrate." if command == "clear_cache"
                              else "Contoare resetate; datele și cache-ul au fost păstrate.", "success")
                    else:
                        raise ValueError("Acțiune necunoscută")
            except (ValueError, NotImplementedError, sqlite3.Error, TimeoutError) as error:
                flash(str(error), "error")
                response_status = 400
            if request.method == "POST" and response_status == 200:
                return redirect(url_for("laboratory"), code=303)
            variants = lab.registry.list_variants()
            selected = next(info for info in variants if info.id == workspace.selected)
            try:
                metrics = workspace.current().metrics()
            except (sqlite3.Error, TimeoutError, NotImplementedError) as error:
                metrics = None
                flash(f"Inițializarea variantei a eșuat: {error}", "error")
                response_status = 503
            return render_template("laboratory.html", variants=variants, selected=selected,
                                   workspace=workspace, metrics=metrics, operations=OPERATIONS,
                                   sizes=SIZES), response_status

    @app.get("/rezultate")
    def results():
        if summary_paths is None:
            root = Path(__file__).resolve().parents[1] / "rezultate"
            paths = [root / "etapa1-sumar.csv", *sorted((root / "etapa2").rglob("*sumar*.csv")),
                     *sorted((root / "etapa2" / "persoana4").rglob("*-summary.csv"))]
        else:
            paths = summary_paths
        return render_template("results.html", sources=load_summaries(paths))

    @app.errorhandler(404)
    def not_found(error):
        return render_template("error.html", code=404,
                               message="Pagina căutată nu se află în catalog."), 404

    @app.errorhandler(400)
    def invalid_request(error):
        return render_template("error.html", code=400,
                               message=error.description), 400

    return app
