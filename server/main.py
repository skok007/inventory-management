from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from pydantic import BaseModel
from datetime import date, timedelta
import itertools
from pydantic import Field
from typing import Literal
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders, restocking_orders, tasks

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str
    # Restocking fields; optional so older records without them still validate
    category: Optional[str] = None
    unit_cost: Optional[float] = None
    quantity_on_hand: Optional[int] = None

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    notes: Optional[str] = None

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False
    purchase_order_id: Optional[str] = None
    purchase_order: Optional[PurchaseOrder] = None

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    # Attach purchase order info so the client can show "Create PO" vs "View PO"
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        po = find_purchase_order(item["id"])
        item_dict["has_purchase_order"] = po is not None
        item_dict["purchase_order_id"] = po["id"] if po else None
        item_dict["purchase_order"] = po
        result.append(item_dict)
    return result

def find_purchase_order(backlog_item_id: str):
    """Return the purchase order for a backlog item, or None"""
    for po in purchase_orders:
        if po["backlog_item_id"] == backlog_item_id:
            return po
    return None

@app.post("/api/purchase-orders", response_model=PurchaseOrder, status_code=201)
def create_purchase_order(request: CreatePurchaseOrderRequest):
    """Create a purchase order for a backlog item (one per item)"""
    if not any(item["id"] == request.backlog_item_id for item in backlog_items):
        raise HTTPException(status_code=404, detail=f"Backlog item {request.backlog_item_id} not found")
    # One PO per backlog item: the dashboard swaps "Create PO" for "View PO" once it exists
    if find_purchase_order(request.backlog_item_id) is not None:
        raise HTTPException(status_code=409, detail="A purchase order already exists for this backlog item")
    if not request.supplier_name.strip():
        raise HTTPException(status_code=400, detail="Supplier name must not be blank")
    if request.quantity <= 0:
        raise HTTPException(status_code=400, detail="Quantity must be positive")
    if request.unit_cost < 0:
        raise HTTPException(status_code=400, detail="Unit cost must not be negative")
    try:
        # Accept a plain date or a full ISO timestamp; only the date part is validated
        date.fromisoformat(request.expected_delivery_date[:10])
    except ValueError:
        raise HTTPException(status_code=400, detail="Expected delivery date must be a valid date (YYYY-MM-DD)")

    # Next PO number = highest existing numeric suffix + 1, so ids stay unique even if
    # seed data is sparse; ids without a numeric suffix are ignored
    next_number = max((int(po["id"].rsplit("-", 1)[-1]) for po in purchase_orders if po["id"].rsplit("-", 1)[-1].isdigit()), default=0) + 1
    po = {
        "id": f"PO-{next_number:04d}",
        "backlog_item_id": request.backlog_item_id,
        "supplier_name": request.supplier_name.strip(),
        "quantity": request.quantity,
        "unit_cost": request.unit_cost,
        "expected_delivery_date": request.expected_delivery_date,
        "status": "Pending",
        "created_date": date.today().isoformat(),
        "notes": request.notes,
    }
    purchase_orders.append(po)
    return po

@app.get("/api/purchase-orders/{backlog_item_id}", response_model=PurchaseOrder)
def get_purchase_order(backlog_item_id: str):
    """Get the purchase order for a backlog item"""
    po = find_purchase_order(backlog_item_id)
    if po is None:
        raise HTTPException(status_code=404, detail=f"No purchase order for backlog item {backlog_item_id}")
    return po

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

@app.get("/api/reports/quarterly")
def get_quarterly_reports(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get quarterly performance reports (honours the global filters)"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    # Reverse lookup (YYYY-MM -> quarter) from the shared QUARTER_MAP so quarters are defined once
    month_to_quarter = {m: q for q, ms in QUARTER_MAP.items() for m in ms}

    quarters = {}
    for order in filtered_orders:
        # Match on the YYYY-MM prefix only; a substring match could hit the day portion
        quarter = month_to_quarter.get(order.get('order_date', '')[:7])
        if not quarter:
            continue

        if quarter not in quarters:
            quarters[quarter] = {
                'quarter': quarter,
                'total_orders': 0,
                'total_revenue': 0,
                'delivered_orders': 0,
                'avg_order_value': 0,
                'fulfillment_rate': 0
            }

        quarters[quarter]['total_orders'] += 1
        quarters[quarter]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[quarter]['delivered_orders'] += 1

    result = []
    for data in quarters.values():
        # Every entry has at least one order, so the divisions are safe
        data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
        data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)

    result.sort(key=lambda x: x['quarter'])
    return result

@app.get("/api/reports/monthly-trends")
def get_monthly_trends(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get month-over-month trends (honours the global filters)"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    months = {}
    for order in filtered_orders:
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        month_key = order_date[:7]  # YYYY-MM

        if month_key not in months:
            months[month_key] = {
                'month': month_key,
                'order_count': 0,
                'revenue': 0,
                'delivered_count': 0
            }

        months[month_key]['order_count'] += 1
        months[month_key]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[month_key]['delivered_count'] += 1

    result = sorted(months.values(), key=lambda x: x['month'])
    return result

# Restocking

# Supplier lead time in days by category; unlisted categories use the default
LEAD_TIME_DAYS = {
    'Circuit Boards': 10,
    'Controllers': 14,
    'Sensors': 7,
    'Actuators': 12,
    'Power Supplies': 9,
    'Mechanical': 5,
    'Consumables': 3,
}
DEFAULT_LEAD_TIME_DAYS = 7

class RestockingLineItem(BaseModel):
    sku: str
    quantity: int

class CreateRestockingOrderRequest(BaseModel):
    items: List[RestockingLineItem]

def build_restock_line(forecast: dict, quantity: int) -> dict:
    """Price a restock line and attach its lead time from the forecast record"""
    category = forecast.get('category')
    return {
        'sku': forecast['item_sku'],
        'name': forecast['item_name'],
        'category': category,
        'quantity_on_hand': forecast['quantity_on_hand'],
        'forecasted_demand': forecast['forecasted_demand'],
        'quantity': quantity,
        'unit_cost': forecast['unit_cost'],
        'line_cost': round(quantity * forecast['unit_cost'], 2),
        'lead_time_days': LEAD_TIME_DAYS.get(category, DEFAULT_LEAD_TIME_DAYS),
    }

def quantity_on_order_by_sku() -> dict:
    """Units already on order per SKU, summed across every submitted restocking order.

    Orders are never marked delivered (no delivery simulation), so every order in
    restocking_orders counts as incoming stock until the server restarts.
    """
    on_order = {}
    for order in restocking_orders:
        for line in order['items']:
            on_order[line['sku']] = on_order.get(line['sku'], 0) + line['quantity']
    return on_order

def restock_shortfall(forecast: dict, quantity_on_order: int = 0) -> int:
    """Units still needed to cover forecasted demand after on-hand and on-order stock;
    zero when stock already covers it. Over-ordering never makes this negative."""
    return max(0, forecast['forecasted_demand'] - forecast['quantity_on_hand'] - quantity_on_order)

@app.get("/api/restocking/recommendations")
def get_restocking_recommendations(budget: float = Query(0, ge=0, allow_inf_nan=False)):
    """Recommend restock lines for a budget, most urgent (largest remaining shortfall) first"""
    on_order = quantity_on_order_by_sku()
    # Pair each forecast with its remaining shortfall once, so submitted orders
    # shrink (or remove) a SKU's line without touching the demand forecast data
    candidates = [(f, restock_shortfall(f, on_order.get(f['item_sku'], 0))) for f in demand_forecasts]
    candidates = [(f, shortfall) for f, shortfall in candidates if shortfall > 0]
    # Urgency is the size of the shortfall; ties keep a stable order by SKU
    candidates.sort(key=lambda c: (-c[1], c[0]['item_sku']))

    lines = []
    for f, shortfall in candidates:
        line = build_restock_line(f, shortfall)
        # Recommendation-only field: units of this SKU already on submitted orders
        line['quantity_on_order'] = on_order.get(f['item_sku'], 0)
        lines.append(line)

    # Money math runs in integer cents: summing floats like 6.2 or 18.75 drifts by ~1e-12,
    # which could wrongly reject the last line when the budget equals max_budget.
    cents = lambda amount: round(amount * 100)
    # Slider ceiling: the cost of covering every shortfall in full, built from the same
    # rounded line costs the greedy fill uses so the two always agree
    max_budget = sum(cents(line['line_cost']) for line in lines) / 100

    # Greedy fill with whole lines only. A line that does not fit is skipped
    # rather than ending the search, so cheaper lower-priority lines can still fit.
    remaining_cents = cents(budget)
    items = []
    for line in lines:
        line_cents = cents(line['line_cost'])
        if line_cents <= remaining_cents:
            items.append(line)
            remaining_cents -= line_cents

    return {
        'budget': budget,
        'max_budget': max_budget,
        'total_cost': round(sum(line['line_cost'] for line in items), 2),
        'items': items,
    }

@app.post("/api/restocking/orders", status_code=201)
def create_restocking_order(request: CreateRestockingOrderRequest):
    """Submit a restocking order; prices and lead times come from server data, not the client"""
    if not request.items:
        raise HTTPException(status_code=400, detail="Order must contain at least one item")

    forecasts_by_sku = {f['item_sku']: f for f in demand_forecasts}
    lines = []
    for item in request.items:
        forecast = forecasts_by_sku.get(item.sku)
        if forecast is None:
            raise HTTPException(status_code=400, detail=f"Unknown SKU {item.sku}")
        if item.quantity <= 0:
            raise HTTPException(status_code=400, detail=f"Quantity for {item.sku} must be positive")
        lines.append(build_restock_line(forecast, item.quantity))

    # The slowest supplier sets when the whole order is complete
    lead_time_days = max(line['lead_time_days'] for line in lines)
    today = date.today()
    order = {
        'id': str(len(restocking_orders) + 1),
        'order_number': f"RST-{len(restocking_orders) + 1:04d}",
        'status': 'Submitted',
        'submitted_date': today.isoformat(),
        'lead_time_days': lead_time_days,
        'expected_delivery': (today + timedelta(days=lead_time_days)).isoformat(),
        'items': lines,
        'total_value': round(sum(line['line_cost'] for line in lines), 2),
    }
    restocking_orders.append(order)
    return order

@app.get("/api/restocking/orders")
def get_restocking_orders():
    """List submitted restocking orders, newest first"""
    return list(reversed(restocking_orders))

# Tasks (Tasks modal in the header profile menu)

# The client also shows built-in demo tasks with small integer ids (1, 2, ...) and
# tells the two kinds apart by id, so server-created ids start well above those
FIRST_TASK_ID = 1000
task_id_counter = itertools.count(FIRST_TASK_ID)

class Task(BaseModel):
    id: int
    title: str
    priority: Literal['high', 'medium', 'low']
    dueDate: str
    status: Literal['pending', 'completed']

class CreateTaskRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    priority: Literal['high', 'medium', 'low'] = 'medium'
    dueDate: str

def find_task(task_id: int) -> dict:
    """Return the stored task or raise 404"""
    for task in tasks:
        if task['id'] == task_id:
            return task
    raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

@app.get("/api/tasks", response_model=List[Task])
def get_tasks():
    """List tasks, newest first (the client shows them in the order received)"""
    return list(reversed(tasks))

@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(request: CreateTaskRequest):
    """Create a pending task"""
    title = request.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Task title must not be blank")

    # A monotonic counter, not len()+1 or max()+1: both reuse the id of a deleted
    # task (max()+1 when the newest one was deleted), which stale client state could mix up
    task = {
        'id': next(task_id_counter),
        'title': title,
        'priority': request.priority,
        'dueDate': request.dueDate,
        'status': 'pending',
    }
    tasks.append(task)
    return task

@app.patch("/api/tasks/{task_id}", response_model=Task)
def toggle_task(task_id: int):
    """Flip a task between pending and completed"""
    task = find_task(task_id)
    task['status'] = 'completed' if task['status'] == 'pending' else 'pending'
    return task

@app.delete("/api/tasks/{task_id}", response_model=Task)
def delete_task(task_id: int):
    """Delete a task and return it"""
    task = find_task(task_id)
    tasks.remove(task)
    return task

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
