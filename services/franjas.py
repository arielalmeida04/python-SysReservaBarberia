from model.franja_horaria import FranjaHoraria
from repositories.franjas import FranjaRepository
from repositories.transacciones import transaccion
from utils.errores import ErrorApi


class FranjaService:
    def __init__(self, franjas: FranjaRepository):
        self.franjas = franjas

    def listar_todas(self) -> list[FranjaHoraria]:
        return self.franjas.listar_todas()

    def cambiar_habilitada(
        self, franja_id: int, habilitada: bool
    ) -> FranjaHoraria:
        with transaccion(self.franjas.sesion):
            franja = self.franjas.obtener_por_id(
                franja_id, bloquear=True
            )
            if franja is None:
                raise ErrorApi(
                    404, "franja_no_encontrada", "La franja no existe."
                )
            self.franjas.actualizar_habilitada(franja, habilitada)
        return franja
