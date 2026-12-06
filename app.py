from flask import Flask, jsonify, render_template

app = Flask(__name__)
APP_VERSION = "2.0"


@app.route("/")
def home():
    # Pass the version to the template so it stays in sync with this file.
    return render_template("index.html", version=APP_VERSION)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/health")
def health():
    # This endpoint gives deployment tools a simple health check.
    return jsonify(status="healthy"), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
