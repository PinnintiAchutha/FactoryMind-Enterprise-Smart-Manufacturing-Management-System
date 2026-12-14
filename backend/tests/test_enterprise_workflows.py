"""Additional enterprise workflow, edge-case, error-handling, and integration tests."""

from datetime import date, datetime, timedelta, timezone


def test_auth_password_change_and_token_validation(client, auth_headers):
    # Register a temporary user and test password change + invalid token handling
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "username": "pwd_tester",
            "email": "pwd_tester@factorymind.io",
            "full_name": "Password Tester",
            "password": "OldPassword!1",
        },
    )
    assert reg.status_code == 201

    # Duplicate registration fails with 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "username": "pwd_tester",
            "email": "pwd_tester@factorymind.io",
            "full_name": "Password Tester",
            "password": "OldPassword!1",
        },
    )
    assert dup.status_code == 409

    login = client.post("/api/v1/auth/login", json={"username": "pwd_tester", "password": "OldPassword!1"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Wrong current password returns 400
    bad_chg = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "WrongPassword!", "new_password": "NewPassword!2"},
    )
    assert bad_chg.status_code == 400

    # Valid password change succeeds
    ok_chg = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "OldPassword!1", "new_password": "NewPassword!2"},
    )
    assert ok_chg.status_code == 200

    # Invalid bearer token rejected
    bad_tok = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert bad_tok.status_code == 401

    # Passing access token as refresh token fails
    wrong_type = client.post("/api/v1/auth/refresh", json={"refresh_token": token})
    assert wrong_type.status_code == 401


def test_production_csv_import_product_update_and_order_delete(client, auth_headers):
    headers = auth_headers("prod_mgr")
    all_prods = client.get("/api/v1/production/products", headers=headers).json()
    assert len(all_prods) >= 1
    keyword = all_prods[0]["name"].split()[0]
    prods = client.get(f"/api/v1/production/products?search={keyword}", headers=headers).json()
    assert len(prods) >= 1
    sku = prods[0]["sku"]

    # Update product
    upd = client.patch(
        f"/api/v1/production/products/{prods[0]['id']}",
        headers=headers,
        json={"reorder_level": 75},
    )
    assert upd.status_code == 200
    assert upd.json()["reorder_level"] == 75

    # Bulk CSV import (1 valid row + 1 unknown SKU row)
    csv_body = (
        "product_sku,factory_id,target_quantity,priority,due_date\n"
        f"{sku},1,150,high,{(datetime.now(timezone.utc) + timedelta(days=5)).isoformat()}\n"
        "UNKNOWN-SKU,1,50,normal,\n"
    ).encode("utf-8")
    imp = client.post(
        "/api/v1/production/orders/import/csv",
        headers=headers,
        files={"file": ("orders.csv", csv_body, "text/csv")},
    )
    assert imp.status_code == 200
    assert imp.json()["imported_count"] == 1
    assert len(imp.json()["errors"]) == 1

    # Filter orders & schedules, update & delete an order
    orders = client.get("/api/v1/production/orders?status=planned&page_size=50", headers=headers).json()["items"]
    assert len(orders) >= 1
    target_oid = orders[0]["id"]

    started = client.patch(f"/api/v1/production/orders/{target_oid}", headers=headers, json={"status": "in_progress"})
    assert started.status_code == 200
    assert started.json()["actual_start"] is not None

    deleted = client.delete(f"/api/v1/production/orders/{target_oid}", headers=headers)
    assert deleted.status_code == 200

    scheds = client.get("/api/v1/production/schedules", headers=headers)
    assert scheds.status_code == 200


def test_machines_filters_sensors_downtime_and_utilization(client, auth_headers):
    headers = auth_headers("maint_eng")
    machines = client.get("/api/v1/machines?status=running", headers=headers).json()
    assert len(machines) >= 1
    mid = machines[0]["id"]

    upd = client.patch(f"/api/v1/machines/{mid}", headers=headers, json={"utilization_pct": 88.5})
    assert upd.status_code == 200
    assert upd.json()["utilization_pct"] == 88.5

    sensors = client.get(f"/api/v1/machines/{mid}/sensors?limit=10", headers=headers)
    assert sensors.status_code == 200

    downtime = client.get(f"/api/v1/machines/{mid}/downtime", headers=headers)
    assert downtime.status_code == 200

    util = client.get("/api/v1/machines/analytics/utilization", headers=headers)
    assert util.status_code == 200
    assert len(util.json()["items"]) >= 1

    recs = client.get("/api/v1/maintenance/recommendations", headers=headers)
    assert recs.status_code == 200
    assert "items" in recs.json()


def test_inventory_master_data_and_movements_filters(client, auth_headers):
    headers = auth_headers("inv_mgr")
    factories = client.get("/api/v1/organizations/factories", headers=headers).json()

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"code": "WH-TST-09", "name": "Test Warehouse 9", "factory_id": factories[0]["id"], "location": "Bay 9"},
    )
    assert wh.status_code == 201
    wh_id = wh.json()["id"]

    sup = client.post(
        "/api/v1/inventory/suppliers",
        headers=headers,
        json={
            "code": "SUP-TST-09",
            "name": "Test Alloys Ltd",
            "contact_person": "Asha Mehta",
            "email": "asha@testalloys.io",
            "phone": "+91-90000-11111",
        },
    )
    assert sup.status_code == 201
    sup_id = sup.json()["id"]

    mat = client.post(
        "/api/v1/inventory/materials",
        headers=headers,
        json={
            "sku": "RM-TST-09",
            "name": "Titanium Rod",
            "category": "Alloys",
            "unit": "kg",
            "unit_cost": 45.0,
            "reorder_point": 100.0,
            "safety_stock": 40.0,
            "supplier_id": sup_id,
        },
    )
    assert mat.status_code == 201
    mat_id = mat.json()["id"]

    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"warehouse_id": wh_id, "raw_material_id": mat_id, "quantity_on_hand": 60.0, "bin_location": "Z-99"},
    )
    assert item.status_code == 201
    assert item.json()["is_low_stock"] is True

    low = client.get("/api/v1/inventory/items?low_stock_only=true", headers=headers).json()
    assert any(i["id"] == item.json()["id"] for i in low)

    movs = client.get(f"/api/v1/inventory/movements?inventory_item_id={item.json()['id']}", headers=headers)
    assert movs.status_code == 200
    assert len(movs.json()) >= 1


def test_quality_filters_validations_and_summary(client, auth_headers):
    headers = auth_headers("qc_mgr")
    batches = client.get("/api/v1/production/batches", headers=headers).json()

    # passed + rejected > sample_size should fail validation (400)
    bad = client.post(
        "/api/v1/quality/inspections",
        headers=headers,
        json={"batch_id": batches[0]["id"], "inspector_name": "QC", "sample_size": 10, "passed_count": 8, "rejected_count": 5},
    )
    assert bad.status_code == 400

    assert client.get("/api/v1/quality/inspections?result=failed", headers=headers).status_code == 200
    assert client.get("/api/v1/quality/defects?severity=major", headers=headers).status_code == 200
    assert client.get("/api/v1/quality/capa?status=closed", headers=headers).status_code == 200
    summary = client.get("/api/v1/quality/summary", headers=headers)
    assert summary.status_code == 200
    assert "total_inspections" in summary.json()


def test_organizations_workforce_customers_reports_admin_edge_cases(client, auth_headers):
    headers = auth_headers("admin")

    # Update factory & department
    facs = client.get("/api/v1/organizations/factories?active_only=true", headers=headers).json()
    assert len(facs) >= 1
    ufac = client.patch(f"/api/v1/organizations/factories/{facs[0]['id']}", headers=headers, json={"daily_capacity_units": 6800})
    assert ufac.status_code == 200

    depts = client.get(f"/api/v1/organizations/departments?factory_id={facs[0]['id']}", headers=headers).json()
    assert len(depts) >= 1
    udept = client.patch(f"/api/v1/organizations/departments/{depts[0]['id']}", headers=headers, json={"target_efficiency_pct": 91.5})
    assert udept.status_code == 200

    # Workforce filters, update, and attendance upsert
    emps = client.get("/api/v1/workforce/employees?status=active", headers=headers).json()
    assert len(emps) >= 1
    uemp = client.patch(f"/api/v1/workforce/employees/{emps[0]['id']}", headers=headers, json={"productivity_score": 94.0})
    assert uemp.status_code == 200
    assert client.get("/api/v1/workforce/shifts?shift_name=morning", headers=headers).status_code == 200
    assert client.get("/api/v1/workforce/attendance", headers=headers).status_code == 200

    # Customer creation & search
    cust = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "customer_code": "CUST-TST-88",
            "name": "Apex Aerospace",
            "industry": "Aerospace",
            "contact_name": "Elena Rostova",
            "email": "elena@apexaero.io",
            "phone": "+1-555-0888",
            "tier": "strategic",
        },
    )
    assert cust.status_code == 201
    assert len(client.get("/api/v1/customers?search=Apex", headers=headers).json()) == 1

    # Reports date filtering & invalid report type 400
    start = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    end = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rep = client.get(f"/api/v1/reports/production?start_date={start}&end_date={end}&factory_id={facs[0]['id']}", headers=headers)
    assert rep.status_code == 200
    assert client.get("/api/v1/reports/invalid_type", headers=headers).status_code == 400

    # Notifications mark-all-read & admin activity/backups list/404
    assert client.post("/api/v1/notifications/mark-all-read", headers=headers).status_code == 200
    assert client.get("/api/v1/admin/activity/summary", headers=headers).status_code == 200
    assert client.get("/api/v1/admin/backups", headers=headers).status_code == 200
    assert client.post("/api/v1/admin/backups/nonexistent.json/restore", headers=headers).status_code == 404
