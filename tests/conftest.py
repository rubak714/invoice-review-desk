# Tests written by Claude (AI). Idea and direction: Rubaiya.
"""Shared helpers. Every test gets its own empty database in a temporary folder."""

import io
import re

import pytest

from reviewdesk import create_app, store


@pytest.fixture
def database(tmp_path):
    path = str(tmp_path / "test.sqlite3")
    connection = store.connect(path)
    store.create_tables(connection)
    yield connection
    connection.close()


class Browser:
    """The Flask test client, plus the form token a real browser would send."""

    def __init__(self, app):
        self.client = app.test_client()

    def get(self, path):
        return self.client.get(path)

    def post(self, path, **data):
        page = self.client.get("/").get_data(as_text=True)
        token = re.search(r'name="form_token" value="([0-9a-f]+)"', page).group(1)
        return self.client.post(path, data={"form_token": token, **data}, follow_redirects=True)

    def upload(self, invoices, orders):
        return self.post(
            "/uploads",
            invoices=(io.BytesIO(invoices), "invoices.csv"),
            orders=(io.BytesIO(orders), "orders.csv"),
        )


@pytest.fixture
def browser(tmp_path):
    return Browser(create_app(str(tmp_path / "web.sqlite3")))
