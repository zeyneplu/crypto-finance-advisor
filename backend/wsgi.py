"""Entry point: `flask --app backend/wsgi run` or `python backend/wsgi.py`."""
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(port=5000)
