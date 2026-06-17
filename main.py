from dotenv import load_dotenv
load_dotenv()

from app.api import app  # noqa: F401


def run():
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    run()
