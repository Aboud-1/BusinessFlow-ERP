ALL = {"*"}
PERMISSIONS = {
 "admin": ALL,
 "manager": {"dashboard.read","products.read","categories.read","warehouses.read","inventory.read","customers.read","suppliers.read","sales.read","sales.create","sales.post","purchases.read","purchases.create","purchases.post","payments.read","payments.create","expenses.read","expenses.create","expenses.post","income.read","income.create","income.post","returns.read","returns.create","returns.post","accounting.read","reports.read","audit.read","settings.read"},
 "sales": {"dashboard.read","products.read","categories.read","warehouses.read","inventory.read","customers.read","customers.write","sales.read","sales.create","sales.post","payments.read","payments.create","returns.read","returns.create","returns.post","reports.read"},
 "inventory": {"dashboard.read","products.read","products.write","categories.read","categories.write","warehouses.read","warehouses.write","inventory.read","inventory.adjust","inventory.transfer","purchases.read","reports.read"},
 "accountant": {"dashboard.read","products.read","categories.read","warehouses.read","inventory.read","customers.read","suppliers.read","suppliers.write","sales.read","purchases.read","purchases.create","purchases.post","payments.read","payments.create","payments.reverse","expenses.read","expenses.create","expenses.post","expenses.reverse","income.read","income.create","income.post","income.reverse","returns.read","returns.post","accounting.read","accounting.write","accounting.post","accounting.reverse","periods.manage","mappings.write","reports.read","reconciliation.read","audit.read","settings.read","settings.write"},
 "purchasing": {"dashboard.read","products.read","categories.read","warehouses.read","inventory.read","suppliers.read","suppliers.write","purchases.read","purchases.create","purchases.post","payments.read","returns.read","returns.create","reports.read"},
}
def permissions_for(role: str) -> list[str]:
    return sorted(PERMISSIONS.get(role, set()))
def has_permission(role: str, perm: str) -> bool:
    p = PERMISSIONS.get(role, set())
    return "*" in p or perm in p
