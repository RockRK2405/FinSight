# Importing FastAPI main class to create our app
from fastapi import FastAPI

# Importing the router from another file (modular route management)
from app.api import endpoints

# Creating a FastAPI app instance with metadata for Swagger UI docs
app = FastAPI(
    title="Bank Statement Analyzer",
    description="Extract, Categorize, and Visualize Transactions from Bank Statements",
    version="1.0.0"
)
# Mounting the router which contains all the endpoint routes
# Include your endpoint routes
app.include_router(endpoints.router)

# Basic health check route
@app.get("/", tags=["Health Check"])
async def health_check():
    return {"status": "Running", "message": "Bank Statement Analyzer is ready!"}



#  uvicorn main:app --reload   to run your async app