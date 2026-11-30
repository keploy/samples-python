import unittest

from app import app, users

NON_OBJECT_BODIES = ('["alice", "password"]', '"alice"', "null")


class AuthJSONBodyTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def post(self, path, body):
        return self.client.post(path, data=body, content_type="application/json")

    def test_login_rejects_non_object_json(self):
        for body in NON_OBJECT_BODIES:
            with self.subTest(body=body):
                self.assertEqual(self.post("/login", body).status_code, 401)

    def test_register_rejects_non_object_json(self):
        for body in NON_OBJECT_BODIES:
            with self.subTest(body=body):
                self.assertEqual(self.post("/register", body).status_code, 400)

    def test_valid_register_then_login_still_works(self):
        creds = '{"username": "w5b-user", "password": "pw"}'
        self.addCleanup(users.pop, "w5b-user", None)
        self.assertEqual(self.post("/register", creds).status_code, 201)
        self.assertEqual(self.post("/login", creds).status_code, 200)


if __name__ == "__main__":
    unittest.main()
