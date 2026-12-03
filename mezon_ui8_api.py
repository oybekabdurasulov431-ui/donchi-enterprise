"""MEZON UI 8.0 — permission-scoped search and activity feed.

Search never accepts store IDs or table names from client input.
All results are bounded and omit customer debt details, passwords and tokens.
"""
from fastapi import Depends, Request, Query

def install(app):
    from server import connection, allrows, get_user, role, store_from

    @app.get('/api/v16/search')
    def ui8_search(request: Request, q: str = Query(min_length=2, max_length=80),
                   user=Depends(get_user)):
        role(user, ['owner', 'manager', 'superadmin'])
        text = q.strip()
        if len(text) < 2:
            return {'items': []}
        # Treat LIKE wildcard characters as literal search text.
        pattern = '%' + text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        results = []
        def append(kind, title, detail, view, rows):
            for row in rows:
                results.append({'kind':kind, 'title':str(row[title] or ''),
                                'detail':str(row[detail] or '') if detail else '',
                                'view':view})
        with connection() as db:
            if user['role'] == 'superadmin':
                stores = allrows(db, """SELECT name,plan FROM stores
                    WHERE LOWER(name) LIKE LOWER(?) ESCAPE '\\'
                    ORDER BY name LIMIT 20""", (pattern,))
                append('Do‘kon','name','plan','platform',stores)
                leads = allrows(db, """SELECT name,business FROM demo_inquiries
                    WHERE LOWER(name) LIKE LOWER(?) ESCAPE '\\'
                       OR LOWER(business) LIKE LOWER(?) ESCAPE '\\'
                    ORDER BY created_at DESC LIMIT 15""", (pattern,pattern))
                append('Demo so‘rovi','name','business','inquiries',leads)
                support = allrows(db, """SELECT t.subject,s.name AS store_name
                    FROM sa6_support_tickets t JOIN stores s ON s.id=t.store_id
                    WHERE LOWER(t.subject) LIKE LOWER(?) ESCAPE '\\'
                    ORDER BY t.created_at DESC LIMIT 15""", (pattern,))
                append('Support','subject','store_name','platform',support)
            else:
                store_id = store_from(request, user, db, ['owner', 'manager'])['id']
                products=allrows(db, """SELECT name,unit FROM products
                    WHERE store_id=? AND LOWER(name) LIKE LOWER(?) ESCAPE '\\'
                    ORDER BY name LIMIT 15""", (store_id,pattern))
                append('Mahsulot','name','unit','products',products)
                customers=allrows(db, """SELECT name,phone FROM customers
                    WHERE store_id=? AND (LOWER(name) LIKE LOWER(?) ESCAPE '\\'
                    OR phone LIKE ? ESCAPE '\\') ORDER BY name LIMIT 15""",
                    (store_id,pattern,pattern))
                append('Mijoz','name','phone','customers',customers)
                sales=allrows(db, """SELECT id,created_at FROM sales
                    WHERE store_id=? AND id LIKE ? ESCAPE '\\'
                    ORDER BY created_at DESC LIMIT 12""", (store_id,pattern))
                append('Savdo','id','created_at','sales-history',sales)
                if user['role'] == 'owner':
                    staff=allrows(db, """SELECT full_name,username FROM users
                        WHERE store_id=? AND (LOWER(full_name) LIKE LOWER(?) ESCAPE '\\'
                         OR LOWER(username) LIKE LOWER(?) ESCAPE '\\')
                        ORDER BY full_name LIMIT 12""", (store_id,pattern,pattern))
                    append('Xodim','full_name','username','team',staff)
        return {'items':results[:60]}

    @app.get('/api/v16/activity')
    def ui8_activity(request: Request, user=Depends(get_user)):
        role(user, ['owner','manager'])
        with connection() as db:
            store_id=store_from(request,user,db,['owner','manager'])['id']
            items=allrows(db, """SELECT username,action,created_at FROM audit
                WHERE store_id=? ORDER BY created_at DESC LIMIT 70""",(store_id,))
        return {'items':items}
