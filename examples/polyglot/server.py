"""Static analysis fixture only. The native library is intentionally not loaded."""

from ctypes import CDLL

from fastapi import FastAPI

app = FastAPI()


@app.get("/orders")
def orders():
    return CDLL("./orders.so").count_orders()
