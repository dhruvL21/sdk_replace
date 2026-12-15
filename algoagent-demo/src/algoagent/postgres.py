"""PostgreSQL adapter; parameterized queries and atomic multi-SKU updates."""
from .models import Product

class PostgresStore:
    def __init__(self, dsn: str):
        self.dsn = dsn

    def _connect(self):
        import psycopg
        return psycopg.connect(self.dsn, connect_timeout=5)

    def products(self):
        with self._connect() as conn:
            rows = conn.execute("SELECT sku,name,size,stock,unit_cost,created_on,last_sale,sold_30,lead_days,safety_stock FROM inventory ORDER BY sku").fetchall()
            return [Product(*row) for row in rows]

    def adjust(self, changes, operation_id):
        from psycopg.types.json import Jsonb
        if not changes or len({sku for sku,_,_ in changes}) != len(changes):
            raise ValueError("Invalid or duplicate changes.")
        payload = [list(item) for item in changes]
        with self._connect() as conn:
            claimed = conn.execute("INSERT INTO agent_operations(operation_id, request, result) VALUES (%s,%s,'[]'::jsonb) ON CONFLICT DO NOTHING RETURNING operation_id", (operation_id,Jsonb(payload))).fetchone()
            if not claimed:
                prior, result = conn.execute("SELECT request,result FROM agent_operations WHERE operation_id=%s",(operation_id,)).fetchone()
                if prior != payload:
                    raise ValueError("Operation ID already used for different changes.")
                return result
            rows=[]
            for sku, delta, expected in sorted(changes):
                row=conn.execute("UPDATE inventory SET stock=stock+%s WHERE sku=%s AND stock=%s AND stock+%s>=0 RETURNING stock",(delta,sku,expected,delta)).fetchone()
                if not row:
                    raise ValueError("Stock changed or insufficient stock; no changes applied.")
                rows.append({"sku":sku,"before":expected,"change":delta,"after":row[0]})
            conn.execute("UPDATE agent_operations SET result=%s WHERE operation_id=%s",(Jsonb(rows),operation_id))
            return rows
