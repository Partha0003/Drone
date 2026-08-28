"""
ResQ-AI: Authentication & Role-Based Access Control Verification Test (STEP 13A)
---------------------------------------------------------------------------------
Verifies all acceptance criteria for Step 13A:
1. Users table & database initializes.
2. Demo mission operator account exists.
3. Demo rescue coordinator account exists.
4. Passwords are NOT stored in plaintext.
5. Correct operator credentials authenticate.
6. Correct rescuer credentials authenticate.
7. Wrong password fails.
8. Unknown username fails.
9. Role validation accepts mission_operator.
10. Role validation accepts rescue_coordinator.
11. Invalid role is rejected.
12. User lookup works by ID and username.
13. Flask GET /login returns 200.
14. Flask POST /login operator authentication & redirect.
15. Flask POST /login rescuer authentication & redirect.
16. Flask POST /login invalid credentials returns 401.
17. Unauthenticated access to protected routes redirects to /login.
18. Operator accessing /rescuer returns 403 Forbidden.
19. Rescuer accessing /operator returns 403 Forbidden.
20. GET /logout clears session.
"""

import sys
import os
import shutil

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Add app directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'app')))

from database import DatabaseManager
from auth import (
    validate_role,
    create_demo_users,
    authenticate_user,
    ALLOWED_ROLES,
)
from app import app


def test_auth_suite():
    print("=" * 65)
    print("     RESQ-AI: AUTHENTICATION VERIFICATION TEST (STEP 13A)")
    print("=" * 65)

    test_db_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), 'temp_auth_db'))
    os.makedirs(test_db_dir, exist_ok=True)
    test_db_path = os.path.join(test_db_dir, 'test_auth.db')

    if os.path.exists(test_db_path):
        os.remove(test_db_path)

    # TEST 1: Database initializes
    print("\n[TEST 1] Testing user database table initialization...")
    db = DatabaseManager(db_path=test_db_path)
    print("  [PASS] Users table initialized successfully.")

    # TEST 2 & 3: Demo users creation
    print("\n[TEST 2 & 3] Testing demo accounts population...")
    create_demo_users(db)
    op_user = db.get_user_by_username("operator")
    resc_user = db.get_user_by_username("rescuer")

    assert op_user is not None, "Operator user was not created"
    assert resc_user is not None, "Rescuer user was not created"
    assert op_user["role"] == "mission_operator"
    assert resc_user["role"] == "rescue_coordinator"
    print("  [PASS] Demo accounts created: 'operator' (mission_operator), 'rescuer' (rescue_coordinator).")

    # TEST 4: Passwords are not plaintext
    print("\n[TEST 4] Testing password hash storage (No plaintext)...")
    assert op_user["password_hash"] != "operator123", "Operator password stored as plaintext!"
    assert resc_user["password_hash"] != "rescuer123", "Rescuer password stored as plaintext!"
    assert op_user["password_hash"].startswith("scrypt:") or op_user["password_hash"].startswith("pbkdf2:"), "Unrecognized hash format"
    print("  [PASS] Passwords are securely hashed with Werkzeug hashing algorithms.")

    # TEST 5 & 6: Correct credentials authenticate
    print("\n[TEST 5 & 6] Testing credential verification...")
    auth_op = authenticate_user("operator", "operator123", db)
    assert auth_op is not None and auth_op["role"] == "mission_operator"
    auth_resc = authenticate_user("rescuer", "rescuer123", db)
    assert auth_resc is not None and auth_resc["role"] == "rescue_coordinator"
    print("  [PASS] Both operator and rescuer credentials authenticate successfully.")

    # TEST 7 & 8: Wrong credentials rejected
    print("\n[TEST 7 & 8] Testing authentication failure cases...")
    wrong_pw = authenticate_user("operator", "wrong_password", db)
    assert wrong_pw is None, "Wrong password was accepted!"
    wrong_user = authenticate_user("nonexistent_user", "password123", db)
    assert wrong_user is None, "Unknown user was accepted!"
    print("  [PASS] Incorrect passwords and unknown users are properly rejected.")

    # TEST 9, 10, 11: Role validation
    print("\n[TEST 9-11] Testing role validation whitelist...")
    assert validate_role("mission_operator") is True
    assert validate_role("rescue_coordinator") is True
    assert validate_role("admin") is False
    assert validate_role("super_user") is False
    assert validate_role("") is False
    print("  [PASS] Role whitelist strictly enforces 'mission_operator' and 'rescue_coordinator'.")

    # TEST 12: User lookup
    print("\n[TEST 12] Testing user lookup by ID and username...")
    u1 = db.get_user_by_id(op_user["id"])
    assert u1 is not None and u1["username"] == "operator"
    print(f"  [PASS] Successfully retrieved user by ID: {u1['username']} ({u1['display_name']}).")

    # =========================================================================
    # FLASK TEST CLIENT INTEGRATION TESTS
    # =========================================================================
    print("\n--- Testing Flask Session & Route Protection with test_client() ---")
    app.config['TESTING'] = True
    client = app.test_client()

    # TEST 13: GET /login
    print("\n[TEST 13] Testing GET /login...")
    res = client.get('/login')
    assert res.status_code == 200
    assert b"ResQ-AI" in res.data
    print("  [PASS] GET /login returned HTTP 200 with login form.")

    # TEST 14: POST /login operator
    print("\n[TEST 14] Testing POST /login operator credentials...")
    res_op = client.post('/login', data={'username': 'operator', 'password': 'operator123'}, follow_redirects=False)
    assert res_op.status_code == 302
    assert '/operator' in res_op.headers['Location']
    print("  [PASS] Operator login succeeded and redirected to /operator.")

    # TEST 15: POST /login rescuer
    print("\n[TEST 15] Testing POST /login rescuer credentials...")
    with client.session_transaction() as sess:
        sess.clear()
    res_resc = client.post('/login', data={'username': 'rescuer', 'password': 'rescuer123'}, follow_redirects=False)
    assert res_resc.status_code == 302
    assert '/rescuer' in res_resc.headers['Location']
    print("  [PASS] Rescuer login succeeded and redirected to /rescuer.")

    # TEST 16: POST /login invalid
    print("\n[TEST 16] Testing POST /login with invalid credentials...")
    res_bad = client.post('/login', data={'username': 'operator', 'password': 'bad_password'})
    assert res_bad.status_code == 401
    assert b"Invalid username or password" in res_bad.data
    print("  [PASS] Invalid login returned HTTP 401 with error message.")

    # TEST 17: Unauthenticated access redirect
    print("\n[TEST 17] Testing unauthenticated access to protected routes...")
    with client.session_transaction() as sess:
        sess.clear()
    res_unauth1 = client.get('/operator', follow_redirects=False)
    assert res_unauth1.status_code == 302
    assert '/login' in res_unauth1.headers['Location']
    res_unauth2 = client.get('/rescuer', follow_redirects=False)
    assert res_unauth2.status_code == 302
    assert '/login' in res_unauth2.headers['Location']
    res_unauth3 = client.get('/', follow_redirects=False)
    assert res_unauth3.status_code == 302
    assert '/login' in res_unauth3.headers['Location']
    print("  [PASS] Unauthenticated access to /operator, /rescuer, and / redirects to /login.")

    # TEST 18: Operator attempting rescuer route
    print("\n[TEST 18] Testing operator accessing rescuer route (Forbidden)...")
    client.post('/login', data={'username': 'operator', 'password': 'operator123'})
    res_op_resc = client.get('/rescuer')
    assert res_op_resc.status_code == 403
    assert b"Access Denied" in res_op_resc.data
    print("  [PASS] Operator attempting to access /rescuer received HTTP 403 Access Denied.")

    # TEST 19: Rescuer attempting operator route
    print("\n[TEST 19] Testing rescuer accessing operator route (Forbidden)...")
    with client.session_transaction() as sess:
        sess.clear()
    client.post('/login', data={'username': 'rescuer', 'password': 'rescuer123'})
    res_resc_op = client.get('/operator')
    assert res_resc_op.status_code == 403
    assert b"Access Denied" in res_resc_op.data
    print("  [PASS] Rescuer attempting to access /operator received HTTP 403 Access Denied.")

    # TEST 20: Logout clears session
    print("\n[TEST 20] Testing /logout...")
    res_logout = client.get('/logout', follow_redirects=False)
    assert res_logout.status_code == 302
    assert '/login' in res_logout.headers['Location']
    # Check that protected route is now inaccessible
    res_check = client.get('/operator', follow_redirects=False)
    assert res_check.status_code == 302
    print("  [PASS] /logout successfully cleared session and restored login protection.")

    # Cleanup temp db
    if os.path.exists(test_db_dir):
        try:
            shutil.rmtree(test_db_dir)
        except Exception:
            pass

    print("\n" + "=" * 65)
    print("  ALL 20 AUTHENTICATION ACCEPTANCE TESTS PASSED! [OK]")
    print("=" * 65)
    return 0


if __name__ == '__main__':
    sys.exit(test_auth_suite())
