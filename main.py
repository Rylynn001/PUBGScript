from fastapi import FastAPI

from api import router


app = FastAPI(title="PUBG 音效提醒")
app.include_router(router)
