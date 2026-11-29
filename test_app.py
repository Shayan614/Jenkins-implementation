from app import APP_VERSION, app


def test_home_returns_ok():
    """The home page returns HTTP 200."""
    response = app.test_client().get("/")
    assert response.status_code == 200


def test_home_shows_configured_version():
    """The home page displays the configured app version."""
    response = app.test_client().get("/")
    assert f"Version {APP_VERSION}" in response.get_data(as_text=True)


def test_about_returns_ok():
    """The about page returns HTTP 200."""
    response = app.test_client().get("/about")
    assert response.status_code == 200


def test_health_returns_healthy():
    """The health endpoint returns HTTP 200 and the expected JSON."""
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "healthy"}
