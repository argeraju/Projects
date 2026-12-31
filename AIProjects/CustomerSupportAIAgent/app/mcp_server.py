from app.database import initialize_database
from app.tools import mcp


def main() -> None:
    initialize_database()
    mcp.run()


if __name__ == "__main__":
    main()
