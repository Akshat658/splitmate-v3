import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from fastapi import HTTPException
from main import app, allowed, ledger, validate_expense, member, ExpenseInput, current_user
from uuid import uuid4
class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.doc={"members":[{"id":"a","email":"a@test.com"},{"id":"b","email":"b@test.com"}],"expenses":[],"settlements":[]}
    def test_health(self): self.assertEqual(TestClient(app).get("/health").json(),{"status":"ok"})
    def test_unauthenticated(self): self.assertEqual(TestClient(app).get("/api/bootstrap").status_code,401)
    @patch.dict("os.environ",{"ALLOWED_EMAILS":"a@test.com, B@test.com"})
    def test_allowlist(self):
        self.assertTrue(allowed("b@test.com"));self.assertFalse(allowed("c@test.com"))
    def test_nonmember(self):
        with self.assertRaises(HTTPException) as e: member(self.doc,{"email":"stranger@test.com"})
        self.assertEqual(e.exception.status_code,404)
    def test_exact_split(self):
        e=ExpenseInput(title="Lunch",amount=10001,payer="a",shares={"a":5001,"b":5000},category="Food",date="2026-11-30")
        validate_expense(self.doc,e)
        self.doc["expenses"].append(e.model_dump())
        self.assertEqual(ledger(self.doc),{"a":5000,"b":-5000})
        self.doc["settlements"].append({"from":"b","to":"a","amount":5000})
        self.assertEqual(ledger(self.doc),{"a":0,"b":0})
    def test_bad_shares(self):
        e=ExpenseInput(title="Lunch",amount=100,payer="a",shares={"a":99},category="Food",date="2026-11-30")
        with self.assertRaises(HTTPException):validate_expense(self.doc,e)
    def test_outsider_payer(self):
        e=ExpenseInput(title="Lunch",amount=100,payer="stranger",shares={"a":100},category="Food",date="2026-11-30")
        with self.assertRaises(HTTPException):validate_expense(self.doc,e)
    def test_multiple_payers(self):
        e=ExpenseInput(title="Snacks",amount=30000,payer="a",payments={"a":10000,"b":20000},shares={"a":15000,"b":15000},category="Food",date="2026-11-30")
        validate_expense(self.doc,e)
        self.doc["expenses"].append(e.model_dump())
        self.assertEqual(ledger(self.doc),{"a":-5000,"b":5000})
    def test_bad_contributions(self):
        e=ExpenseInput(title="Snacks",amount=30000,payer="a",payments={"a":10000,"b":10000},shares={"a":15000,"b":15000},category="Food",date="2026-11-30")
        with self.assertRaises(HTTPException): validate_expense(self.doc,e)
if __name__=="__main__":unittest.main()
