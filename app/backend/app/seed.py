from app.database import init_db


def seed() -> None:
    init_db()


if __name__ == "__main__":
    seed()
    print("Seeded local Price Tracker database.")
