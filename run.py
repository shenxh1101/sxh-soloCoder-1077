import os
import sys
from app import create_app, scheduler


def main():
    config_path = os.environ.get("API_DIFF_CONFIG")
    app, config = create_app(config_path)

    host = config["server"]["host"]
    port = config["server"]["port"]
    debug = config["server"]["debug"]

    print(f"Starting API Diff Service on {host}:{port}")
    print(f"Debug mode: {debug}")

    try:
        app.run(host=host, port=port, debug=debug, use_reloader=False)
    except (KeyboardInterrupt, SystemExit):
        print("Shutting down scheduler...")
        if scheduler.running:
            scheduler.shutdown()
        sys.exit(0)


if __name__ == "__main__":
    main()
