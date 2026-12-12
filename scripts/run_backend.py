import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "backend.app.main:create_app",
        factory=True,
        host=os.getenv("API_HOST", "127.0.0.1"),
        port=int(os.getenv("PORT") or os.getenv("API_PORT", "8000")),
        workers=1,
        timeout_keep_alive=5,
    )
