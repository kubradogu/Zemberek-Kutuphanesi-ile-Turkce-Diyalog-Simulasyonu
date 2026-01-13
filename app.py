from db import init_db
from interface import Interface

def main():
    init_db()
    Interface().run()

if __name__ == "__main__":
    main()
