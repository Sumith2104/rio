import sys
sys.path.insert(0, "student_success_platform/src")
from auth_service import AuthService

auth = AuthService()
print("1. Testing valid student login (sumith.u@reva.edu.in)...")
res = auth.authenticate_user("sumith.u@reva.edu.in", "password123")
print("   Authenticated:", res.get("authenticated"))
print("   User:", res.get("user"))

if res.get("authenticated"):
    token = res.get("access_token")
    decoded = auth.decode_access_token(token)
    print("   Decoded token payload:", decoded)
    print("   JWT verification SUCCESS!")

print("\n2. Testing valid faculty login (ramesh.kumar@reva.edu.in)...")
res_fac = auth.authenticate_user("ramesh.kumar@reva.edu.in", "password123")
print("   Authenticated:", res_fac.get("authenticated"))
print("   User:", res_fac.get("user"))

print("\n3. Testing invalid password...")
res_fail = auth.authenticate_user("sumith.u@reva.edu.in", "wrongpass")
print("   Authenticated (should be False):", res_fail.get("authenticated"))

print("\n4. Checking latest audit logs...")
logs = auth.get_recent_audit_logs(limit=5)
print(f"   Retrieved {len(logs)} audit logs from DB:")
for l in logs:
    print(f"   - [{l.get('actor_role')}] {l.get('action')} on {l.get('resource')} status={l.get('status')}")

