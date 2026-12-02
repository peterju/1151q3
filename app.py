import sqlite3

from pkg.book_tools import (
    connect_db,
    export_books,
    find_book,
    get_all_books,
    get_last_books,
    get_statistics,
    initialize_database,
    insert_book,
    search_books,
    show_books,
    update_borrowed,
)


DB_FILE = 'books.db'
INPUT_FILE = 'books.json'
OUTPUT_FILE = 'output.json'

MENU_OPTIONS = {
    '1': '顯示全部書籍',
    '2': '新增書籍',
    '3': '查詢書籍',
    '4': '變更借閱狀態',
    '5': '顯示最後 3 筆書籍與統計',
    '6': '匯出書籍資料',
    '7': '離開系統',
}


def input_text(prompt: str) -> str:
    """依 prompt 提示輸入，回傳去除前後空白的非空文字。"""
    while True:
        text = input(prompt).strip()
        if text:
            return text
        print('不可空白，請重新輸入。')


def add_book(conn: sqlite3.Connection) -> None:
    """讀取書籍資料後，使用 conn 新增至資料庫；無回傳值。"""
    while True:
        book_id = input_text('請輸入書籍編號：')
        # 書籍編號重複時，只需重新輸入編號。
        if not find_book(conn, book_id):
            break
        print('書籍編號已存在，請重新輸入。')

    title = input_text('請輸入書名：')
    author = input_text('請輸入作者：')
    while True:
        try:
            price = int(input('請輸入價格：').strip())
            if price > 0:
                break
        except ValueError:
            pass
        print('價格須為大於 0 的整數，請重新輸入。')

    # 確認資料後才寫入；預設為可借閱。
    insert_book(conn, book_id, title, author, price)
    print('新增成功。')


def change_status(conn: sqlite3.Connection) -> None:
    """使用 conn 依書籍編號切換借閱狀態；無回傳值。"""
    book_id = input('請輸入書籍編號：').strip()
    books = find_book(conn, book_id)
    if not books:
        print('查無此書籍編號。')
        return

    # 書籍編號不可重複，因此查詢結果最多只有一筆。
    book = books[0]
    # 資料庫以 0 和 1 表示借閱狀態。
    borrowed = 0 if book['borrowed'] == 1 else 1
    update_borrowed(conn, book_id, borrowed)
    status = '已借出' if borrowed == 1 else '可借閱'
    print(f'「{book["title"]}」的狀態已變更為：{status}')


def show_statistics(conn: sqlite3.Connection) -> None:
    """使用 conn 顯示最後 3 筆書籍及統計資料；無回傳值。"""
    summary, available, borrowed = get_statistics(conn)
    if summary['book_count'] == 0:
        print('目前沒有書籍資料。')
        return

    print('\n--- 最後 3 筆書籍 ---')
    show_books(get_last_books(conn))
    print('\n--- 書籍統計 ---')
    print(f'書籍總數：{summary["book_count"]}')
    print(f'可借閱：{available}')
    print(f'已借出：{borrowed}')
    print(f'價格合計：{summary["total_price"]:,} 元')
    print(f'平均價格：{summary["average_price"]:,.2f} 元')


def main() -> None:
    """準備資料庫並顯示主選單；無參數及回傳值。"""
    try:
        conn = connect_db(DB_FILE)
    except sqlite3.Error as error:
        print(f'無法連接資料庫：{error}')
        return

    try:
        try:
            imported = initialize_database(conn, INPUT_FILE)
            if imported >= 0:
                print(f'已匯入 {imported} 筆初始書籍資料。')
        except FileNotFoundError:
            print(f'找不到 {INPUT_FILE}，程式結束。')
            return
        except ValueError as error:
            print(f'{INPUT_FILE} 格式錯誤：{error}')
            return
        except OSError as error:
            print(f'無法讀取初始書籍資料：{error}')
            return
        except sqlite3.Error as error:
            print(f'無法準備書籍資料庫：{error}')
            return

        while True:
            print('\n--- 簡易書籍管理系統 ---')
            for number, label in MENU_OPTIONS.items():
                print(f'{number}. {label}')
            print('------------------------')
            choice = input('請選擇功能：').strip()
            if choice not in MENU_OPTIONS:
                print('選項錯誤，請重新選擇。')
                continue
            operation = MENU_OPTIONS[choice]

            try:
                if choice == '1':
                    print('\n--- 全部書籍 ---')
                    show_books(get_all_books(conn))
                elif choice == '2':
                    add_book(conn)
                elif choice == '3':
                    keyword = input_text('請輸入書名關鍵字：')
                    results = search_books(conn, keyword)
                    if results:
                        print('\n--- 查詢結果 ---')
                        show_books(results)
                    else:
                        print('查無符合的書籍。')
                elif choice == '4':
                    change_status(conn)
                elif choice == '5':
                    show_statistics(conn)
                elif choice == '6':
                    count = export_books(conn, OUTPUT_FILE)
                    print(f'已匯出 {count} 筆書籍資料至 {OUTPUT_FILE}。')
                elif choice == '7':
                    print('系統已退出。')
                    break
            except sqlite3.IntegrityError as error:
                conn.rollback()
                print(f'{operation}失敗，資料不符合資料庫限制：{error}')
            except sqlite3.Error as error:
                conn.rollback()
                print(f'{operation}失敗，資料庫錯誤：{error}')
            except OSError as error:
                print(f'{operation}失敗：{error}')
    finally:
        # SQLite 的 with 交易管理不會自動關閉連線。
        conn.close()


main()
