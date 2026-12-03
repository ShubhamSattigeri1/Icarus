"""Demo application for AgentRTX integration testing."""

import jinja2
import uvicorn
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

app = FastAPI(title="AgentRTX Demo App")

# Create custom Jinja2 environment to avoid caching issues
jinja_env = jinja2.Environment(
    loader=jinja2.FileSystemLoader("templates"),
    autoescape=jinja2.select_autoescape(["html", "xml"]),
    enable_async=True,
)

# In-memory storage for demo
users = {"admin": "password123", "testuser": "testpass"}
sessions = {}

MIN_PASSWORD_LENGTH = 8


async def render_template(template_name: str, context: dict) -> HTMLResponse:
    """Render template with custom Jinja2 environment."""
    template = jinja_env.get_template(template_name)
    content = await template.render_async(context)
    return HTMLResponse(content=content)


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Home page with navigation."""
    return await render_template("home.html", {"request": request})


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Login page with form."""
    return await render_template("login.html", {"request": request})


@app.post("/login")
async def login(request: Request, username: str = Form(...), password: str = Form(...)):
    """Process login form."""
    if username in users and users[username] == password:
        sessions[username] = True
        return RedirectResponse(url="/dashboard", status_code=303)
    return await render_template("login.html", {"request": request, "error": "Invalid credentials"})


@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    """Registration page with form."""
    return await render_template("register.html", {"request": request})


@app.post("/register")
async def register(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),  # noqa: ARG001
    password: str = Form(...),
    confirm_password: str = Form(...),
):
    """Process registration form."""
    errors = []
    if username in users:
        errors.append("Username already exists")
    if password != confirm_password:
        errors.append("Passwords do not match")
    if len(password) < MIN_PASSWORD_LENGTH:
        errors.append("Password must be at least 8 characters")

    if errors:
        return await render_template("register.html", {"request": request, "errors": errors})

    users[username] = password
    return RedirectResponse(url="/login", status_code=303)


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    """User dashboard (requires login)."""
    return await render_template("dashboard.html", {"request": request})


@app.get("/search", response_class=HTMLResponse)
async def search_page(request: Request):
    """Search page with form."""
    return await render_template("search.html", {"request": request})


@app.post("/search", response_class=HTMLResponse)
async def search(
    request: Request,
    query: str = Form(...),
    category: str = Form("all"),  # noqa: ARG001
):
    """Process search form."""
    # Simulate search results
    results = [
        {"title": f"Result 1 for '{query}'", "url": "/result/1"},
        {"title": f"Result 2 for '{query}'", "url": "/result/2"},
        {"title": f"Result 3 for '{query}'", "url": "/result/3"},
    ]
    return await render_template(
        "search.html",
        {"request": request, "results": results, "query": query},
    )


@app.get("/result/{item_id}", response_class=HTMLResponse)
async def result_detail(request: Request, item_id: int):
    """Result detail page."""
    return await render_template("result_detail.html", {"request": request, "item_id": item_id})


@app.get("/profile", response_class=HTMLResponse)
async def profile(request: Request):
    """User profile page with form."""
    return await render_template("profile.html", {"request": request})


@app.post("/profile")
async def update_profile(
    request: Request,
    full_name: str = Form(...),  # noqa: ARG001
    bio: str = Form(""),  # noqa: ARG001
    newsletter: bool = Form(False),  # noqa: ARG001
):
    """Process profile update form."""
    return await render_template("profile.html", {"request": request, "success": "Profile updated"})


@app.get("/settings", response_class=HTMLResponse)
async def settings(request: Request):
    """Settings page with multiple forms."""
    return await render_template("settings.html", {"request": request})


@app.get("/error-page", response_class=HTMLResponse)
async def error_page(request: Request):
    """Page that triggers JavaScript errors."""
    return await render_template("error_page.html", {"request": request})


@app.get("/buttons", response_class=HTMLResponse)
async def buttons_page(request: Request):
    """Page with various button types."""
    return await render_template("buttons.html", {"request": request})


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765)
