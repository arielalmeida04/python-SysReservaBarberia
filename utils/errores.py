from fastapi import HTTPException


class ErrorApi(HTTPException):
    """Error de API con un código estable para que el frontend pueda distinguirlo."""

    def __init__(
        self,
        status_code: int,
        codigo: str,
        mensaje: str,
        *,
        headers: dict[str, str] | None = None,
        **datos,
    ) -> None:
        detalle = {"codigo": codigo, "mensaje": mensaje}
        detalle.update(datos)
        super().__init__(status_code=status_code, detail=detalle, headers=headers)
