def award_purchase_points(conn, invoice_id):
    """Award loyalty points once, inside the caller's payment/order transaction."""
    invoice = conn.execute('''
        SELECT id,ma_kh,tong_tien,payment_status,trang_thai
        FROM invoices WHERE id=?
    ''', (invoice_id,)).fetchone()
    if not invoice or invoice['payment_status'] != 'Đã thanh toán' or invoice['trang_thai'] == 'Đã hủy':
        return 0

    prior_orders = conn.execute('''
        SELECT COUNT(*) FROM invoices
        WHERE ma_kh=? AND id<>? AND payment_status='Đã thanh toán' AND trang_thai!='Đã hủy'
    ''', (invoice['ma_kh'], invoice_id)).fetchone()[0]
    paid_amount = max(0, int(invoice['tong_tien'] or 0))
    spend_points = paid_amount // 10_000
    repeat_points = min(int(prior_orders) * 5, 50)
    points = spend_points + repeat_points
    if points <= 0:
        return 0

    inserted = conn.execute('''
        INSERT OR IGNORE INTO loyalty_transactions(customer_id,invoice_id,points,paid_amount,reason)
        VALUES(?,?,?,?,'purchase')
    ''', (invoice['ma_kh'], invoice_id, points, paid_amount))
    if inserted.rowcount:
        conn.execute('UPDATE customers SET diem_tich_luy=COALESCE(diem_tich_luy,0)+? WHERE id=?',
                     (points, invoice['ma_kh']))
        return points
    return 0


def revoke_purchase_points(conn, invoice_id):
    """Reverse earned points when a paid order is cancelled and refunded."""
    row = conn.execute('''
        SELECT customer_id,points FROM loyalty_transactions
        WHERE invoice_id=? AND reason='purchase'
    ''', (invoice_id,)).fetchone()
    if not row:
        return 0
    points = max(0, int(row['points'] or 0))
    conn.execute('UPDATE customers SET diem_tich_luy=MAX(0,COALESCE(diem_tich_luy,0)-?) WHERE id=?',
                 (points, row['customer_id']))
    conn.execute("UPDATE loyalty_transactions SET reason='purchase_reversed' WHERE invoice_id=? AND reason='purchase'",
                 (invoice_id,))
    return points
