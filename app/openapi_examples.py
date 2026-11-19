"""Add representative seeded-demo examples to every JSON API operation."""

from typing import Any


FIELD_EXAMPLES: dict[str, Any] = {
    "employee_id": "EMP0001",
    "manager_id": "EMP0001",
    "run_id": "PR-2025-04",
    "department_id": "D01",
    "role_id": "R01",
    "request_id": "LR-000001",
    "attendance_id": "ATT-000001",
    "shift_id": "SHIFT_DAY",
    "shift_name": "Day Shift",
    "leave_type_id": "LT_CL",
    "leave_code": "CL",
    "leave_name": "Casual Leave",
    "client_id": "CL-001",
    "client_name": "Meridian Retail Pvt Ltd",
    "invoice_id": "INV-0001",
    "invoice_number": "INV/2025-26/0001",
    "vendor_id": "V-001",
    "vendor_name": "Skyline Realty Holdings",
    "expense_id": "EXP-0001",
    "bill_reference": "BILL-EXAMPLE-001",
    "account_code": "5001",
    "primary_expense_account": "5101",
    "primary_service_line": "4001",
    "revenue_account": "4001",
    "username": "admin@zenithnova.com",
    "email": "vikram.rajan@zenithnova.com",
    "work_email": "vikram.rajan@zenithnova.com",
    "contact_email": "accounts@meridian-demo.example",
    "full_name": "Vikram Rajan",
    "first_name": "Vikram",
    "last_name": "Rajan",
    "search": "Vikram",
    "period": "2025-04",
    "financial_year": "2025-26",
    "regime": "NEW",
    "period_start": "2025-04-01",
    "period_end": "2025-04-30",
    "pay_date": "2025-05-03",
    "effective_date": "2025-04-01",
    "effective_from": "2025-04-01",
    "effective_to": "2025-04-30",
    "hire_date": "2018-01-15",
    "attendance_date": "2026-09-01",
    "start_date": "2025-04-01",
    "end_date": "2025-04-30",
    "as_of": "2025-04-30",
    "date": "2025-04-30",
    "reason": "Approved for the April payroll cycle",
    "description": "Example business record",
    "notes": "Example note",
    "name": "Casual Leave",
    "code": "CL",
    "city": "Bengaluru",
    "state": "Karnataka",
    "state_or_region": "Tamil Nadu",
    "country": "IN",
    "client_type": "DOMESTIC",
    "payment_behaviour": "normal",
    "gst_registration": "DEMO-GSTIN-0001",
    "payment_mode": "NEFT",
    "currency": "INR",
    "employment_status": "ACTIVE",
    "employment_type": "PERMANENT",
    "work_location": "Bengaluru",
    "work_mode": "HYBRID",
    "employee_name": "Vikram Rajan",
    "password": "AdminPass123!",
    "page": 1,
    "size": 10,
    "year": 2025,
    "month": 4,
    "format": "csv",
    "file_format": "csv",
    "since": "2025-04-01",
    "is_active": True,
    "include_inactive": False,
    "amount": 1000.0,
    "monthly_fixed_gross": 100000.0,
    "status": "PAID",
}


def _sample(schema: dict[str, Any], components: dict[str, Any], field: str = "") -> Any:
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        return _sample(components.get(name, {}), components)
    if "const" in schema:
        return schema["const"]
    if "enum" in schema and schema["enum"]:
        return schema["enum"][0]
    if "anyOf" in schema:
        choices = [choice for choice in schema["anyOf"] if choice.get("type") != "null"]
        return _sample(choices[0], components, field) if choices else None
    if "oneOf" in schema and schema["oneOf"]:
        return _sample(schema["oneOf"][0], components, field)
    kind = schema.get("type")
    if kind == "object" or "properties" in schema:
        props = schema.get("properties", {})
        required = schema.get("required", list(props))
        return {key: _sample(value, components, key) for key, value in props.items() if key in required}
    if kind == "array":
        return [_sample(schema.get("items", {}), components, field)]
    if field in FIELD_EXAMPLES:
        return FIELD_EXAMPLES[field]
    if schema.get("format") == "date":
        return "2025-04-30"
    if schema.get("format") == "date-time":
        return "2025-04-30T12:00:00"
    if schema.get("format") == "time":
        return "09:00:00"
    if schema.get("format") == "email":
        return "vikram.rajan@zenithnova.com"
    if kind == "string":
        return "Example"
    if kind == "integer":
        return schema.get("default", schema.get("minimum", 1))
    if kind == "number":
        return schema.get("default", schema.get("minimum", 100.0))
    if kind == "boolean":
        return schema.get("default", False)
    return None


def add_operation_examples(openapi: dict[str, Any]) -> dict[str, Any]:
    """Mutate OpenAPI with usable request, parameter, and response examples."""
    components = openapi.get("components", {}).get("schemas", {})
    for path, path_item in openapi.get("paths", {}).items():
        for method, operation in path_item.items():
            if method not in {"get", "post", "put", "patch", "delete"}:
                continue
            for parameter in operation.get("parameters", []):
                if parameter.get("in") == "path" or parameter.get("in") == "query":
                    name = parameter.get("name", "")
                    if "example" not in parameter and "examples" not in parameter:
                        parameter["example"] = FIELD_EXAMPLES.get(
                            name,
                            "2025-04-30" if name.endswith("date") or name.endswith("_date") else "Example",
                        )
            request_content = operation.get("requestBody", {}).get("content", {}).get("application/json")
            if request_content and "examples" not in request_content and "example" not in request_content:
                request_content["examples"] = {
                    "demo": {
                        "summary": "Representative seeded-demo request",
                        "value": _sample(request_content.get("schema", {}), components),
                    }
                }
            for response in operation.get("responses", {}).values():
                content = response.get("content", {}).get("application/json")
                if content and "examples" not in content and "example" not in content:
                    content["examples"] = {
                        "demo": {
                            "summary": "Representative seeded-demo response",
                            "value": _sample(content.get("schema", {}), components),
                        }
                    }
                    break
    return openapi
