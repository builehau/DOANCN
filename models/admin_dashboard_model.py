import os,sqlite3
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo

def get_db_connection():
    p=os.path.join(os.path.dirname(os.path.dirname(__file__)),'database','store.db'); c=sqlite3.connect(p,timeout=10); c.row_factory=sqlite3.Row; return c

def get_dashboard_data():
    conn=get_db_connection()
    try:
        today_vn=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).date()
        today=today_vn.isoformat()
        # SQLite CURRENT_TIMESTAMP is UTC; dashboards use Vietnam business dates.
        revenue=conn.execute("SELECT COALESCE(SUM(tong_tien),0) FROM invoices WHERE date(COALESCE(paid_at,ngay_lap),'+7 hours')=? AND payment_status='Đã thanh toán'",(today,)).fetchone()[0]
        orders=conn.execute("SELECT COUNT(*) FROM invoices WHERE date(ngay_lap,'+7 hours')=?",(today,)).fetchone()[0]
        customers=conn.execute('SELECT COUNT(*) FROM customers').fetchone()[0]
        low=conn.execute("""
            SELECT COUNT(*) FROM products p
            LEFT JOIN (
                SELECT product_id,SUM(so_luong) AS total_stock
                FROM product_stock GROUP BY product_id
            ) stock ON stock.product_id=p.id
            WHERE COALESCE(stock.total_stock,p.so_luong,0)<10
              AND COALESCE(p.trang_thai,'Đang bán')='Đang bán'
        """).fetchone()[0]
        pending_confirmation=conn.execute("SELECT COUNT(*) FROM invoices WHERE trang_thai='Đã đặt'").fetchone()[0]
        pending_cancel=conn.execute("SELECT COUNT(*) FROM invoices WHERE trang_thai='Yêu cầu hủy'").fetchone()[0]
        pending_feedback=conn.execute("SELECT COUNT(*) FROM feedbacks WHERE COALESCE(trang_thai,'Chờ xử lý') NOT IN ('Đã xử lý','Đã phản hồi','Đã trả lời')").fetchone()[0]
        recent=conn.execute('SELECT i.*,c.ten_kh FROM invoices i JOIN customers c ON c.id=i.ma_kh ORDER BY i.ngay_lap DESC LIMIT 5').fetchall()
        by_day={r['d']:r['v'] for r in conn.execute("SELECT date(COALESCE(paid_at,ngay_lap),'+7 hours') d,SUM(tong_tien) v FROM invoices WHERE payment_status='Đã thanh toán' AND date(COALESCE(paid_at,ngay_lap),'+7 hours')>=date('now','+7 hours','-6 day') GROUP BY date(COALESCE(paid_at,ngay_lap),'+7 hours')")}
        chart=[{'date_label':(today_vn-timedelta(days=i)).isoformat(),'val':by_day.get((today_vn-timedelta(days=i)).isoformat(),0)} for i in range(6,-1,-1)]
        return revenue,orders,customers,low,recent,chart,pending_confirmation,pending_cancel,pending_feedback
    finally:conn.close()
