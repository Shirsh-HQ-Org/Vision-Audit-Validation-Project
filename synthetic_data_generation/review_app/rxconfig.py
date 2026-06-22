import reflex as rx

config = rx.Config(
    app_name="review_app",
    title="Dataset Review",
    description="Review and annotate synthetic document datasets",
    # Server configuration
    api_url="http://localhost:8000",
    frontend_port=3000,
    backend_port=8000,
    # Environment
    env=rx.Env.DEV,
)
