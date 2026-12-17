from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from pydantic import ValidationError

from app.datastore import store
from app.errors import ToolError
from app.schemas import ToolRequest
from app.auth import authenticate

from app.registry import (
    TOOL_REGISTRY,
    get_tool_definitions
)


app = FastAPI(
    title="Alcovia Assistant Tool Service",
    description=(
        "Authorization-aware tools for students, "
        "parents and coaches."
    ),
    version="1.0.0"
)


@app.exception_handler(ToolError)
async def tool_error_handler(
    request: Request,
    error: ToolError
):
    return JSONResponse(
        status_code=200,
        content=error.to_response()
    )


def validation_error_response(error):

    messages = []

    for item in error.errors():

        location = ".".join(
            str(part)
            for part in item["loc"]
        )

        messages.append(
            f"{location}: {item['msg']}"
        )

    return JSONResponse(
        status_code=200,
        content={
            "ok": False,
            "error": {
                "code": "invalid_request",
                "message": "; ".join(messages)
            }
        }
    )


@app.exception_handler(RequestValidationError)
async def request_validation_handler(
    request: Request,
    error: RequestValidationError
):
    return validation_error_response(error)


@app.get("/tools")
def list_available_tools():

    return get_tool_definitions()


@app.post("/tools/{tool_name}")
def call_tool(
    tool_name: str,
    request: ToolRequest
):

    with store.lock:

        # Verify authenticated identity.
        authenticate(
            request.caller_id,
            request.role
        )

        # Resolve the requested tool.
        definition = TOOL_REGISTRY.get(tool_name)

        if definition is None:
            raise ToolError(
                "not_found",
                "Requested tool does not exist."
            )

        # Validate tool-specific arguments.
        try:
            args = definition[
                "schema"
            ].model_validate(request.args)

        except ValidationError as error:
            return validation_error_response(error)

        # Execute the selected tool.
        result = definition["handler"](
            request.caller_id,
            request.role,
            args
        )

        return {
            "ok": True,
            "data": result
        }


@app.post("/reset")
def reset_dataset():

    store.reset()

    return {
        "ok": True,
        "data": {
            "message": "Dataset restored."
        }
    }