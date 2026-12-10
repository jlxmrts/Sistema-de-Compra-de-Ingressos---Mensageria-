
import random
import time

from celery import shared_task
from django.db import transaction
from django.db.models import F

from .models import Compra, Evento

# fila_orbita_7294


@shared_task(
    bind=True,
    max_retries=3,
    queue='pagamentos'
)
def processar_pagamento(self, compra_id):
    try:
        with transaction.atomic():
            compra = Compra.objects.select_for_update().get(id=compra_id)

            # Só processa compras que estão aguardando ou
            # que precisam retomar uma tentativa.
            if compra.status not in (
                'AGUARDANDO_PAGAMENTO',
                'PROCESSANDO_PAGAMENTO'
            ):
                return {
                    "compra_id": compra_id,
                    "status": compra.status,
                    "ignorado": True
                }

            compra.status = 'PROCESSANDO_PAGAMENTO'
            compra.save(update_fields=['status'])

        tempo_processamento = random.randint(5, 10)

        print(f"Processando pagamento da compra {compra_id}...")

        time.sleep(tempo_processamento)

        pagamento_aprovado = random.choice([True, False])

        if pagamento_aprovado:

            with transaction.atomic():
                compra = Compra.objects.select_for_update().get(id=compra_id)

                # Só finaliza se ainda estiver processando.
                if compra.status != 'PROCESSANDO_PAGAMENTO':
                    return {
                        "compra_id": compra_id,
                        "status": compra.status,
                        "ignorado": True
                    }

                compra.status = 'PAGAMENTO_APROVADO'
                compra.save(update_fields=['status'])

            print(f"Pagamento da compra {compra_id} aprovado!")

            from .tasks_ingressos import emitir_ingressos

            emitir_ingressos.delay(compra_id)

        else:

            with transaction.atomic():
                compra = Compra.objects.select_for_update().get(id=compra_id)

                # A devolução do estoque ocorre apenas uma vez.
                if compra.status == 'PROCESSANDO_PAGAMENTO':

                    Evento.objects.filter(
                        id=compra.evento_id
                    ).update(
                        quantidade_disponivel=(
                            F('quantidade_disponivel')
                            + compra.quantidade
                        )
                    )

                    compra.status = 'PAGAMENTO_RECUSADO'
                    compra.save(update_fields=['status'])

            print(
                f"Pagamento da compra {compra_id} recusado. "
                f"Estoque devolvido."
            )

        return {
            "compra_id": compra_id,
            "aprovado": pagamento_aprovado,
            "tempo": tempo_processamento
        }

    except Exception as erro:
        raise self.retry(exc=erro)
