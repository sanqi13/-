from flask import Flask, render_template, request, jsonify
import oracledb as oracledb
from datetime import datetime
from datetime import timedelta


# -*- coding: utf-8 -*-
app = Flask(__name__)

# 数据库连接配置（请根据实际情况修改）
DB_CONFIG = {
    'user': 'stk',
    'password': 'orcl',
    'dsn': '192.168.64.128:1521/orclpdb1'
}

def get_db_connection():
    return oracledb.connect(**DB_CONFIG)

@app.route('/')
def index():
    return render_template('index.html')

# 股票搜索（返回代码、市场、名称）
@app.route('/api/search_stocks')
def search_stocks():
    keyword = request.args.get('keyword', '').strip()
    if len(keyword) < 1:
        return jsonify([])

    conn = get_db_connection()
    cursor = conn.cursor()
    sql = """
        SELECT stock_code, market, stock_name
        FROM stk.t_stock_info
        WHERE stock_code LIKE :keyword OR stock_name LIKE :keyword
        FETCH FIRST 20 ROWS ONLY
    """
    cursor.execute(sql, [f'%{keyword}%', f'%{keyword}%'])
    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    results = [{'code': row[0], 'market': row[1], 'name': row[2]} for row in rows]
    return jsonify(results)

# 分时数据接口（需要股票代码和市场）
from flask import Flask, render_template, request, jsonify
import oracledb
from datetime import datetime

# ... 其他代码不变 ...

@app.route('/api/chart_data')
def chart_data():
    stock_code = request.args.get('code', '').strip()
    market = request.args.get('market', '').strip()
    if not stock_code or not market:
        return jsonify({'error': '请提供股票代码和市场'}), 400

    today = datetime.now().strftime('%Y%m%d')
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. 分时价格数据（只返回已生成的点，不生成全天序列）
    sql_price = """
        SELECT trade_time, price
        FROM stk.t_stock_price_time
        WHERE stk_code = :code AND market = :market AND trade_date = :trade_date
        ORDER BY trade_time
    """
    cursor.execute(sql_price, [stock_code, market, today])
    rows = cursor.fetchall()
    if not rows:
        # 如果没有数据，返回错误
        return jsonify({'error': f'未找到股票 {stock_code} 的行情数据'}), 404

    times = [row[0] for row in rows]
    prices = [float(row[1]) for row in rows]

    # 2. 获取股票名称
    cursor.execute("SELECT stock_name FROM stk.t_stock_info WHERE stock_code = :code AND market = :market", [stock_code, market])
    name_row = cursor.fetchone()
    stock_name = name_row[0] if name_row else stock_code

    # 3. 统计信息（开盘、最高、最低、昨收、最新）
    open_price = prices[0]  # 第一笔价格作为开盘价（09:30）
    high_price = max(prices)
    low_price = min(prices)
    latest_price = prices[-1]

    # 昨收价从 t_stock_info 获取
    cursor.execute("SELECT yes_close FROM stk.t_stock_info WHERE stock_code = :code AND market = :market", [stock_code, market])
    row = cursor.fetchone()
    yes_close = float(row[0]) if row and row[0] else 0

    change_percent = round((latest_price - yes_close) / yes_close * 100, 2) if yes_close else 0

    cursor.close()
    conn.close()

    return jsonify({
        'stock_code': stock_code,
        'stock_name': stock_name,
        'market': market,
        'times': times,
        'prices': prices,
        'open': open_price,
        'high': high_price,
        'low': low_price,
        'yes_close': yes_close,
        'latest': latest_price,
        'change_percent': change_percent
    })

            
@app.route('/api/stock_list')
def stock_list():
    page = request.args.get('page', 1, type=int)
    size = request.args.get('size', 20, type=int)
    order_by = request.args.get('order_by', 'change_pct')
    order_dir = request.args.get('order_dir', 'desc')

    # 字段映射（白名单）
    allowed_order = {
        'stock_code': 's.stock_code',
        'stock_name': 'i.stock_name',
        'market': 's.market',
        'board_type': 'i.board_type',
        'cur_price': 's.cur_price',
        'yes_close': 's.yes_close',
        'change_pct': 'change_pct'
    }
    if order_by not in allowed_order:
        order_by = 'change_pct'
    col = allowed_order[order_by]
    dir = 'ASC' if order_dir.upper() == 'ASC' else 'DESC'

    offset = (page - 1) * size

    conn = get_db_connection()
    cursor = conn.cursor()

    # 总记录数
    cursor.execute("""
        SELECT COUNT(*) FROM stk.t_stock_status
        WHERE trade_date = TO_CHAR(SYSDATE, 'yyyymmdd')
    """)
    total = cursor.fetchone()[0]

    # 动态 SQL（使用白名单 col 和 dir，安全）
    sql = f"""
        SELECT 
            s.stock_code,
            s.market,
            i.stock_name,
            i.board_type,
            s.cur_price,
            s.yes_close,
            ROUND((s.cur_price - s.yes_close) / NULLIF(s.yes_close, 0) * 100, 2) AS change_pct
        FROM stk.t_stock_status s
        JOIN stk.t_stock_info i ON s.stock_code = i.stock_code AND s.market = i.market
        WHERE s.trade_date = TO_CHAR(SYSDATE, 'yyyymmdd')
        ORDER BY {col} {dir}
        OFFSET {offset} ROWS FETCH NEXT {size} ROWS ONLY
    """
    cursor.execute(sql)
    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    data = []
    for row in rows:
        data.append({
            'code': row[0],
            'market': row[1],
            'name': row[2],
            'board': row[3],
            'price': float(row[4]),
            'yes_close': float(row[5]),
            'change_percent': float(row[6]) if row[6] is not None else 0
        })

    return jsonify({
        'total': total,
        'page': page,
        'size': size,
        'data': data
    })

@app.route('/list')
def stock_list_page():
    return render_template('list.html')

    cursor.close()
    conn.close()
    return jsonify(limit_up_stocks)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
