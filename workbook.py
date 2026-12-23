"""Excel reorder planner with live formulas: change a service target, order cost or holding rate and every reorder point updates."""
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEAD, INPUT = PatternFill("solid", fgColor="1F4E8C"), PatternFill("solid", fgColor="FFF4CC")


def header(ws, row, names, col=1):
    for c, name in enumerate(names, col):
        cell = ws.cell(row, c, name)
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center")


def widths(ws, sizes):
    for i, w in enumerate(sizes, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def build_workbook(path, plan, table, service, order_cost, holding, cover):
    wb = Workbook()
    dash, ws, pol = wb.active, wb.create_sheet("Reorder plan"), wb.create_sheet("Policy test")
    dash.title = "Dashboard"

    ws["A1"] = "Reorder point and order-up-to level for every lens blank"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "Yellow cells are inputs. Demand figures are units per day from the last 90 days."
    header(ws, 3, ["Class", "Service target", "z"])
    for r, (k, v) in enumerate(service.items(), 4):
        ws.cell(r, 1, k)
        ws.cell(r, 2, v).number_format = "0.0%"
        ws.cell(r, 2).fill = INPUT
        ws.cell(r, 3, f"=_xlfn.NORM.S.INV(B{r})").number_format = "0.00"
    header(ws, 3, ["Setting", "Value"], 5)
    for r, (k, v, fmt) in enumerate((("Cost per purchase order (Rs)", order_cost, "#,##0"), ("Holding cost per year", holding, "0%"),
                                      ("Lead time spread (share of average)", .25, "0%"),
                                      ("Current rule: reorder at days of cover", cover[0], "0"), ("Current rule: fill up to days of cover", cover[1], "0")), 4):
        ws.cell(r, 5, k)
        ws.cell(r, 6, v).number_format = fmt
        ws.cell(r, 6).fill = INPUT
    top = 11
    cols = ["Blank", "Material", "Coating", "Power range", "Class", "Unit cost (Rs)", "Lead time (days)", "Avg per day", "Std dev per day",
            "z", "Safety stock", "Reorder point", "Order quantity", "Order up to", "Planned avg stock (Rs)", "Current rule avg stock (Rs)"]
    header(ws, top, cols)
    first = top + 1
    for r, x in enumerate(plan.itertuples(), first):
        for c, v in enumerate([x.sku, x.material, x.coating, x.power, x.abc, x.unit_cost, x.lead_mean, round(x.mean, 3), round(x.sd, 3)], 1):
            ws.cell(r, c, v)
        ws.cell(r, 7).fill = INPUT
        ws.cell(r, 10, f"=INDEX($C$4:$C$6,MATCH(E{r},$A$4:$A$6,0))").number_format = "0.00"
        ws.cell(r, 11, f"=J{r}*SQRT(G{r}*I{r}^2+H{r}^2*($F$6*G{r})^2)").number_format = "0.0"
        ws.cell(r, 12, f"=ROUNDUP(H{r}*G{r}+K{r},0)")
        ws.cell(r, 13, f"=ROUNDUP(MAX(SQRT(2*H{r}*365*$F$4/($F$5*F{r})),7*H{r}),0)")
        ws.cell(r, 14, f"=L{r}+M{r}")
        ws.cell(r, 15, f"=(K{r}+M{r}/2)*F{r}").number_format = "#,##0"
        ws.cell(r, 16, f"=(H{r}*($F$7+$F$8)/2-H{r}*G{r}/2)*F{r}").number_format = "#,##0"
    last = first + len(plan) - 1
    widths(ws, [14, 18, 13, 15, 7, 10, 10, 9, 9, 6, 9, 9, 10, 9, 13, 13])
    ws.freeze_panes = ws.cell(first, 2)

    header(pol, 1, ["Rule (tested on 91 unseen days)", "Units served from stock", "Demand value served", "Demand value missed (Rs)",
                    "Average stock value (Rs)", "Blanks that ran out", "Days out of stock", "Purchase orders"])
    for r, (name, x) in enumerate(table.iterrows(), 2):
        pol.cell(r, 1, name)
        pol.cell(r, 2, float(x.fill_rate)).number_format = "0.0%"
        pol.cell(r, 3, float(x.value_fill)).number_format = "0.0%"
        pol.cell(r, 4, float(x.missed_value)).number_format = "#,##0"
        pol.cell(r, 5, float(x.stock_value)).number_format = "#,##0"
        for c, k in ((6, "skus_short"), (7, "stockout_days"), (8, "orders")):
            pol.cell(r, c, int(x[k]))
    widths(pol, [42, 12, 12, 14, 14, 11, 11, 11])
    pol["A6"] = "Results come from run.py, which replays the test days under each rule. Changing inputs here does not rerun the test."
    pol["A6"].font = Font(italic=True, color="666666")
    dash["A1"] = "Lens blank inventory planner"
    dash["A1"].font = Font(bold=True, size=16)
    dash["A2"] = "Simulated data"
    header(dash, 4, ["Measure", "Value"])
    rows = [("Lens blanks planned", f"=COUNTA('Reorder plan'!A{first}:A{last})", "0"),
            ("Class A blanks (80% of yearly value)", f"=COUNTIF('Reorder plan'!E{first}:E{last},\"A\")", "0"),
            ("TESTED on 91 unseen days", None, None),
            ("Demand value served: current rule", "='Policy test'!C2", "0.0%"),
            ("Demand value served: planned by class", "='Policy test'!C4", "0.0%"),
            ("Average stock: current rule (Rs)", "='Policy test'!E2", "#,##0"),
            ("Average stock: planned by class (Rs)", "='Policy test'!E4", "#,##0"),
            ("Stock change with the plan", "=B11/B10-1", "+0%;-0%"),
            ("FORMULA ESTIMATE (follows the yellow inputs)", None, None),
            ("Planned average stock (Rs)", f"=SUM('Reorder plan'!O{first}:O{last})", "#,##0"),
            ("Current rule average stock (Rs)", f"=SUM('Reorder plan'!P{first}:P{last})", "#,##0")]
    for r, (name, formula, fmt) in enumerate(rows, 5):
        dash.cell(r, 1, name)
        if formula is None:
            dash.cell(r, 1).font = Font(bold=True, color="1F4E8C")
            continue
        dash.cell(r, 2, formula).number_format = fmt
    dash["A12"].font = dash["B12"].font = Font(bold=True, size=12)
    dash["A16"] = "The formula estimate ignores stock-outs and how orders land, so it differs from the tested result; use it to compare settings."
    dash["A16"].font = Font(italic=True, color="666666")
    top_m = 18
    header(dash, top_m, ["Material", "Planned stock (Rs)", "Current rule (Rs)"])
    for r, m in enumerate(sorted(plan.material.unique()), top_m + 1):
        dash.cell(r, 1, m)
        dash.cell(r, 2, f"=SUMIF('Reorder plan'!$B${first}:$B${last},A{r},'Reorder plan'!$O${first}:$O${last})").number_format = "#,##0"
        dash.cell(r, 3, f"=SUMIF('Reorder plan'!$B${first}:$B${last},A{r},'Reorder plan'!$P${first}:$P${last})").number_format = "#,##0"
    end = top_m + plan.material.nunique()
    widths(dash, [40, 18, 18])
    ch = BarChart()
    ch.type, ch.title, ch.height, ch.width = "bar", "Average stock value by material (formula estimate)", 7.5, 15
    ch.add_data(Reference(dash, min_col=2, max_col=3, min_row=top_m, max_row=end), titles_from_data=True)
    ch.set_categories(Reference(dash, min_col=1, min_row=top_m + 1, max_row=end))
    ch.x_axis.delete = ch.y_axis.delete = False
    ch.y_axis.number_format = "#,##0"
    ch.series[0].graphicalProperties.solidFill = "257DE0"
    ch.series[1].graphicalProperties.solidFill = "C2C2C2"
    dash.add_chart(ch, "E4")
    wb.save(path)
