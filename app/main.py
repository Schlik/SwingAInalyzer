"""Run the local Swing Analyzer application."""

import os

from nicegui import app, ui

from app.api.routes import health
from app.frontend.dashboard import dashboard


def main():
    app.get('/health')(health)
    ui.run(
        dashboard,
        host=os.getenv('APP_HOST', '127.0.0.1'),
        port=int(os.getenv('APP_PORT', '8000')),
        title='Swing Analyzer',
        native=True,
        window_size=(1280, 920),
        dark=True,
        reload=False,
    )


if __name__ == '__main__':
    main()
