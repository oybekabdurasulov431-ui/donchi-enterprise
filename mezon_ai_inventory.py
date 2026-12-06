"""MEZON AI Employee inventory: read-only, session-scoped and isolated by tenant."""
from fastapi import Depends, Request, Query
from fastapi.responses import JSONResponse

def install(app):
    from server import connection, allrows, get_user, store_from

    @app.get("/api/ai-employee/inventory")
    def inventory_lookup(
        request: Request,
        q: str = Query(min_length=2, max_length=80),
        user=Depends(get_user)
    ):
        """Only the authenticated shop owner's or manager's own active products.

        Never accepts store_id from client params, never returns cost, customers,
        margin, debt, supplier details, credentials or arbitrary database rows.
        """
        term=q.strip()
        if len(term)<2:
            return JSONResponse({"items":[], "read_only":True},headers={"Cache-Control":"no-store"})
        pattern="%"+term.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%"
        with connection() as db:
            shop=store_from(request,user,db,["owner","manager"])
            data=allrows(db, """
                SELECT name,sku,unit,price,stock
                FROM products
                WHERE store_id=? AND active=1 AND
                (LOWER(name) LIKE LOWER(?) ESCAPE '\\'
                 OR LOWER(sku) LIKE LOWER(?) ESCAPE '\\')
                ORDER BY CASE WHEN LOWER(name)=LOWER(?) THEN 0 ELSE 1 END, name
                LIMIT 8
            """,(shop["id"],pattern,pattern,term))
        # Stale or empty catalog prices are not assumed to be customer quotes.
        return JSONResponse({
            "items":[{"name":row["name"],"sku":row["sku"],
                      "unit":row["unit"],"price":row["price"],
                      "stock":row["stock"]} for row in data],
            "price_note":"MEZON ichidagi saqlangan narx; yakuniy sotish narxi farq qilishi mumkin",
            "read_only":True
        },headers={"Cache-Control":"no-store, private","X-Content-Type-Options":"nosniff"})
