# Legacy monthly report — written in 2019 by a contractor, never reviewed.
# Material for the HD1 prompt exercise and the HD2 optimisation bonus: slow, hard to test, untyped.
import pandas as pd
import sys

def report(path):
    o = pd.read_csv(path + "/orders.csv", dtype=str, keep_default_na=False)
    l = pd.read_csv(path + "/order_lines.csv", dtype=str, keep_default_na=False)
    p = pd.read_csv(path + "/products.csv", dtype=str, keep_default_na=False)
    res = {}
    for i, row in l.iterrows():
        order = o[o["order_id"] == row["order_id"]]
        if len(order) == 0:
            continue
        order = order.iloc[0]
        if order["status"] == "cancelled":
            continue
        month = order["order_ts"][0:7]
        prod = p[p["product_id"] == row["product_id"]].iloc[0]
        cat = prod["category"]
        k = month + "|" + cat
        if k not in res:
            res[k] = 0
        res[k] = res[k] + int(row["quantity"]) * float(row["unit_price"])
    out = []
    for k in res:
        out.append({"month": k.split("|")[0], "category": k.split("|")[1], "revenue": round(res[k], 2)})
    df = pd.DataFrame(out).sort_values(["month", "category"])
    return df

if __name__ == "__main__":
    print(report(sys.argv[1]).to_string())
