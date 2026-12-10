
import time

from celery import shared_task
from django.db import transaction

from .models import Compra, Notificacao


@shared_task(
    bind=True,
    max_retries=3,
    queue='notificacoes'
)
def enviar_notificacao(self, compra_id):
    try:
        time.sleep(2)

        with transaction.atomic():

            compra = Compra.objects.select_for_update().get(id=compra_id)

            # Evita criar uma notificação duplicada para a compra.
            Notificacao.objects.get_or_create(
                compra=compra,
                defaults={
                    'destinatario': compra.email,
                    'mensagem': (
                        f"Olá, {compra.nome_completo}! "
                        f"Seu pagamento foi aprovado e seus ingressos "
                        f"para {compra.evento.nome} foram emitidos."
                    ),
                    'status': 'ENVIADA'
                }
            )

            if compra.status != 'CONCLUIDO':
                compra.status = 'CONCLUIDO'
                compra.save(update_fields=['status'])

        print(f"Notificação da compra {compra_id} registrada!")

        return {
            "compra_id": compra_id,
            "status": "ENVIADA"
        }

    except Exception as erro:
        raise self.retry(exc=erro)
