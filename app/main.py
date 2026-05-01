from fastapi import FastAPI
from app.lifespan import lifespan
from app.routers import router_v1, service_router


app = FastAPI(title="Document Intake Service", lifespan=lifespan)

app.include_router(router_v1)
app.include_router(service_router)
