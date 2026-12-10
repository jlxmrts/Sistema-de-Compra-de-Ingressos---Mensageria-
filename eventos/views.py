
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.db import transaction
from django.db.models import F
from django.shortcuts import render, redirect, get_object_or_404

from .models import Evento, Compra, Ingresso
from .forms import CompraForm


def listar_eventos(request):
    eventos = Evento.objects.filter(
        status="ATIVO",
        quantidade_disponivel__gt=0
    )

    return render(
        request,
        "eventos/listar_eventos.html",
        {"eventos": eventos}
    )


def comprar_ingresso(request):
    if request.method == "POST":
        form = CompraForm(request.POST)

        if form.is_valid():
            evento = form.cleaned_data["evento"]
            quantidade = form.cleaned_data["quantidade"]

            with transaction.atomic():
                atualizado = Evento.objects.filter(
                    id=evento.id,
                    status="ATIVO",
                    quantidade_disponivel__gte=quantidade
                ).update(
                    quantidade_disponivel=(
                        F("quantidade_disponivel") - quantidade
                    )
                )

                if atualizado == 0:
                    form.add_error(
                        "quantidade",
                        "Ingressos insuficientes."
                    )

                else:
                    evento.refresh_from_db()

                    compra = Compra.objects.create(
                        nome_completo=form.cleaned_data["nome_completo"],
                        email=form.cleaned_data["email"],
                        evento=evento,
                        quantidade=quantidade,
                        valor_total=evento.valor_ingresso * quantidade
                    )

                    from .tasks import processar_pagamento

                    transaction.on_commit(
                        lambda: processar_pagamento.delay(compra.id)
                    )

                    return render(
                        request,
                        "eventos/compra_sucesso.html",
                        {"compra": compra}
                    )

    else:
        form = CompraForm()

    return render(
        request,
        "eventos/comprar.html",
        {"form": form}
    )


def acompanhar_compra(request, compra_id):
    compra = get_object_or_404(
        Compra.objects.select_related("evento"),
        id=compra_id
    )

    ingressos = compra.ingressos.all()

    return render(
        request,
        "eventos/acompanhar_compra.html",
        {
            "compra": compra,
            "ingressos": ingressos
        }
    )


@staff_member_required
def dashboard(request):
    context = {
        "total_eventos": Evento.objects.count(),

        "total_compras": Compra.objects.count(),

        "pendentes": Compra.objects.filter(
            status__in=[
                "AGUARDANDO_PAGAMENTO",
                "PROCESSANDO_PAGAMENTO",
                "PAGAMENTO_APROVADO",
                "EMITINDO_INGRESSOS",
                "AGUARDANDO_NOTIFICACAO"
            ]
        ).count(),

        "concluidas": Compra.objects.filter(
            status="CONCLUIDO"
        ).count(),

        "aprovados": Compra.objects.filter(
            status__in=[
                "PAGAMENTO_APROVADO",
                "EMITINDO_INGRESSOS",
                "AGUARDANDO_NOTIFICACAO",
                "CONCLUIDO"
            ]
        ).count(),

        "recusados": Compra.objects.filter(
            status="PAGAMENTO_RECUSADO"
        ).count(),

        "total_ingressos": Ingresso.objects.count(),

        "falhas": Compra.objects.filter(
            status="ERRO"
        ).count(),

        "compras": Compra.objects.select_related(
            "evento"
        ).order_by("-data_compra")[:100],

        "eventos_ativos": Evento.objects.filter(
            status="ATIVO",
            quantidade_disponivel__gt=0
        )
    }

    if request.method == "POST":
        evento_id = request.POST.get("evento_id")
        quantidade_solicitacoes = request.POST.get(
            "quantidade_solicitacoes"
        )

        try:
            evento = Evento.objects.get(
                id=evento_id,
                status="ATIVO"
            )

            quantidade_solicitacoes = int(
                quantidade_solicitacoes
            )

            if quantidade_solicitacoes not in (10, 50, 100):
                raise ValueError

        except (Evento.DoesNotExist, TypeError, ValueError):
            messages.error(
                request,
                "Selecione um evento e uma quantidade válida."
            )

            return redirect("dashboard")

        from .tasks import processar_pagamento

        criadas = 0

        for i in range(quantidade_solicitacoes):

            with transaction.atomic():

                reservado = Evento.objects.filter(
                    id=evento.id,
                    status="ATIVO",
                    quantidade_disponivel__gte=1
                ).update(
                    quantidade_disponivel=(
                        F("quantidade_disponivel") - 1
                    )
                )

                if not reservado:
                    break

                compra = Compra.objects.create(
                    nome_completo=f"Compra simulada {i + 1}",
                    email=f"simulacao{i + 1}@example.com",
                    evento=evento,
                    quantidade=1,
                    valor_total=evento.valor_ingresso
                )

                transaction.on_commit(
                    lambda compra_id=compra.id:
                    processar_pagamento.delay(compra_id)
                )

                criadas += 1

        messages.success(
            request,
            f"Foram enfileiradas {criadas} solicitações."
        )

        return redirect("dashboard")

    return render(
        request,
        "eventos/dashboard.html",
        context
    )
