
class AuthorMiddleware:
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        ...