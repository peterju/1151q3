import json
import sqlite3


def connect_db(file_name: str) -> sqlite3.Connection:
    """連接 file_name 指定的資料庫，回傳可依欄位名稱取值的連線。"""
    conn = sqlite3.connect(file_name)
    conn.row_factory = sqlite3.Row
    return conn


def read_seed_books(file_name: str) -> list:
    """讀取 file_name 的 UTF-8 JSON，回傳通過格式檢查的書籍串列。"""
    with open(file_name, 'r', encoding='utf-8') as file:
        books = json.load(file)

    if not isinstance(books, list):
        raise ValueError('最外層必須是 JSON 陣列。')

    for number, book in enumerate(books, 1):
        if not isinstance(book, dict):
            raise ValueError(f'第 {number} 筆書籍必須是 JSON 物件。')
        for field in ('id', 'title', 'author'):
            value = book.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'第 {number} 筆的 {field} 必須是非空白文字。')

        price = book.get('price')
        if type(price) is not int or price <= 0:
            raise ValueError(f'第 {number} 筆的 price 必須是正整數。')
        if not isinstance(book.get('borrowed'), bool):
            raise ValueError(f'第 {number} 筆的 borrowed 必須是布林值。')
    return books


def initialize_database(conn: sqlite3.Connection, file_name: str) -> int:
    """用 conn 準備資料表並匯入 file_name，回傳筆數；已有書籍回傳 -1。"""
    conn.execute('''
        CREATE TABLE IF NOT EXISTS books (
            seq INTEGER PRIMARY KEY AUTOINCREMENT,
            id TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            price INTEGER NOT NULL CHECK (price > 0),
            borrowed INTEGER NOT NULL DEFAULT 0
                CHECK (borrowed IN (0, 1))
        )
    ''')
    count = conn.execute('SELECT COUNT(*) FROM books').fetchone()[0]
    if count > 0:
        return -1

    books = read_seed_books(file_name)
    try:
        for book in books:
            conn.execute(
                'INSERT INTO books (id, title, author, price, borrowed) '
                'VALUES (?, ?, ?, ?, ?)',
                (book['id'], book['title'], book['author'], book['price'],
                 int(book['borrowed'])),
            )
        conn.commit()
    except (sqlite3.Error, UnicodeError):
        # 回復本次新增的書籍，下次啟動會在空表重新匯入。
        conn.rollback()
        raise
    return len(books)


def find_book(conn: sqlite3.Connection, book_id: str) -> list:
    """使用 conn 依 book_id 查詢，回傳最多包含一筆書籍的 list。"""
    return conn.execute(
        'SELECT id, title, author, price, borrowed FROM books WHERE id = ?',
        (book_id,),
    ).fetchall()


def get_all_books(conn: sqlite3.Connection) -> list:
    """使用 conn 依新增順序查詢全部書籍，回傳查詢結果的 list。"""
    return conn.execute(
        'SELECT id, title, author, price, borrowed FROM books ORDER BY seq'
    ).fetchall()


def insert_book(conn: sqlite3.Connection, book_id: str, title: str,
                author: str, price: int) -> None:
    """使用 conn 新增書籍編號、書名、作者與價格；無回傳值。"""
    conn.execute(
        'INSERT INTO books (id, title, author, price) VALUES (?, ?, ?, ?)',
        (book_id, title, author, price),
    )
    conn.commit()


def search_books(conn: sqlite3.Connection, keyword: str) -> list:
    """使用 conn 查詢書名包含 keyword 的書籍，回傳查詢結果的 list。"""
    # 先組成搜尋樣式，再將整個樣式視為參數傳入。
    pattern = f'%{keyword}%'
    return conn.execute(
        'SELECT id, title, author, price, borrowed FROM books '
        'WHERE title LIKE ? ORDER BY seq',
        (pattern,),
    ).fetchall()


def update_borrowed(conn: sqlite3.Connection, book_id: str,
                    borrowed: int) -> None:
    """使用 conn 更新 book_id 的借閱狀態 borrowed；無回傳值。"""
    conn.execute('UPDATE books SET borrowed = ? WHERE id = ?',
                 (borrowed, book_id))
    conn.commit()


def get_last_books(conn: sqlite3.Connection) -> list:
    """使用 conn 查詢最後 3 筆書籍，回傳依新增順序排列的 list。"""
    rows = conn.execute(
        'SELECT id, title, author, price, borrowed FROM books '
        'ORDER BY seq DESC LIMIT 3'
    ).fetchall()
    # 先由新到舊取出 3 筆，再反轉成由舊到新。
    return rows[::-1]


def get_statistics(conn: sqlite3.Connection) -> tuple:
    """使用 conn 查詢統計，回傳總計、可借閱數及已借出數的 tuple。"""
    summary = conn.execute(
        'SELECT COUNT(*) AS book_count, SUM(price) AS total_price, '
        'AVG(price) AS average_price FROM books'
    ).fetchone()
    available = conn.execute(
        'SELECT COUNT(*) FROM books WHERE borrowed = ?', (0,)
    ).fetchone()[0]
    borrowed = conn.execute(
        'SELECT COUNT(*) FROM books WHERE borrowed = ?', (1,)
    ).fetchone()[0]
    return summary, available, borrowed


def show_books(books: list) -> None:
    """顯示 books 中的書籍；空資料顯示提示，無回傳值。"""
    if not books:
        print('目前沒有書籍資料。')
        return

    print('編號  書籍編號  書名  作者  價格  狀態')
    for number, book in enumerate(books, 1):
        status = '已借出' if book['borrowed'] == 1 else '可借閱'
        print(f'{number:>4}  {book["id"]}  {book["title"]}  '
              f'{book["author"]}  {book["price"]:>7,}  {status}')


def export_books(conn: sqlite3.Connection, file_name: str) -> int:
    """使用 conn 將全部書籍匯出至 file_name，回傳匯出筆數。"""
    rows = get_all_books(conn)
    # 將 sqlite3.Row 轉成 dict，並將借閱狀態轉成 JSON 布林值。
    books = [
        {
            'id': row['id'],
            'title': row['title'],
            'author': row['author'],
            'price': row['price'],
            'borrowed': bool(row['borrowed']),
        }
        for row in rows
    ]
    with open(file_name, 'w', encoding='utf-8') as file:
        json.dump(books, file, ensure_ascii=False, indent=4)
    return len(books)
