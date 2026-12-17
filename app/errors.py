class ToolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

    def to_response(self):
        return {
            "ok": False,
            "error": {
                "code": self.code,
                "message": self.message
            }
        }