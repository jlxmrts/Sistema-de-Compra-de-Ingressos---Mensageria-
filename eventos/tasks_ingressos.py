
import random
import time

from celery import shared_task
from django.db import transaction

from .models import Compra, Ingresso


@shared_task(
    bind=True,
    max_retries=3,
    queue='ingressos'
)
def emitir_ingressos(self, compra_id):
    try:
        tempo_processamento = random.randint(3, 5)

        print(f"Emitindo ingressos da compra {compra_id}...")

        time.sleep(tempo_processamento)

        with transaction.atomic():

            compra = Compra.objects.select_for_update().get(id=compra_id)

            if compra.status in (
                'AGUARDANDO_NOTIFICACAO',
                'CONCLUIDO'
            ):
                existentes = Ingresso.objects.filter(
                    compra=compra
                ).count()

            elif compra.status == 'PAGAMENTO_APROVADO':

                compra.status = 'EMITINDO_INGRESSOS'
                compra.save(update_fields=['status'])

                existentes = Ingresso.objects.filter(
                    compra=compra
                ).count()

            else:
                return {
                    "compra_id": compra_id,
                    "status": compra.status,
                    "ignorado": True
                }

            faltantes = max(
                0,
                compra.quantidade - existentes
            )

            for _ in range(faltantes):
                Ingresso.objects.create(
                    compra=compra,
                    evento=compra.evento,
                    nome_cliente=compra.nome_completo
                )

            if compra.status != 'CONCLUIDO':
                compra.status = 'AGUARDANDO_NOTIFICACAO'
                compra.save(update_fields=['status'])

        print(f"Ingressos da compra {compra_id} emitidos!")

        from .tasks_notificacoes import enviar_notificacao

        enviar_notificacao.delay(compra_id)

        return {
            "compra_id": compra_id,
            "quantidade": compra.quantidade,
            "tempo": tempo_processamento
        }

    except Exception as erro:
        raise self.retry(exc=erro)
