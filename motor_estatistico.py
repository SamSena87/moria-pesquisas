import csv
import json
from collections import Counter
from pathlib import Path

ARQUIVO_CSV = Path("dados_sheets.csv")
ARQUIVO_SAIDA = Path("resultado_moria.json")
TEMPO_MINIMO_SEGUNDOS = 1

COLUNAS_DISTRIBUICAO = {
    "q1_comunicacao": "Meio de Comunicação (Q1)",
    "q2_preferencia_genero": "Preferência de Gênero (Q2)",
    "q3_mulher_destaque": "Destaque Político Feminino (Q3)",
    "q4_virtude": "Principal Virtude (Q4)",
    "q5_qualidade_vida": "Qualidade de Vida (Q5)",
    "q6_continuidade": "Continuidade do Atual Prefeito (Q6)",
    "voto_estimulado": "Voto Estimulado (Q9)",
    "rejeicao": "Rejeição (Q10)",
}


def ler_csv(caminho: Path):
    if not caminho.exists():
        print(f"[aviso] Arquivo {caminho} não encontrado.")
        return []
    with caminho.open("r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def auditar_fraudes(registros):
    validos, suspeitos, pontos_gps = [], [], []
    total_por_p = Counter()
    fraudes_por_p = Counter()

    for r in registros:
        pid = r.get("pesquisador_id", "N/A").strip() or "N/A"
        total_por_p[pid] += 1

        dur_raw = str(r.get("duracao_segundos", "0")).replace(",", ".").strip()
        try:
            duracao = int(float(dur_raw))
        except ValueError:
            duracao = 0

        is_suspeita = duracao < TEMPO_MINIMO_SEGUNDOS
        if is_suspeita:
            suspeitos.append(r)
            fraudes_por_p[pid] += 1
        else:
            validos.append(r)

        lat_raw = str(r.get("gps_lat", "")).replace(",", ".").strip()
        lng_raw = str(r.get("gps_lng", "")).replace(",", ".").strip()
        if lat_raw and lng_raw:
            try:
                pontos_gps.append({
                    "lat": float(lat_raw),
                    "lng": float(lng_raw),
                    "pesquisador": pid,
                    "duracao": duracao,
                    "regiao": r.get("regiao", ""),
                    "suspeita": is_suspeita,
                })
            except ValueError:
                pass

    ranking = [
        {
            "pesquisador_id": pid,
            "entrevistas_suspeitas": qtd,
            "total_coletado": total_por_p[pid],
            "taxa_anomalia_pct": round((qtd / total_por_p[pid]) * 100, 1),
        }
        for pid, qtd in fraudes_por_p.most_common()
    ]
    return validos, suspeitos, ranking, pontos_gps


def calcular_percentuais(registros, campo):
    total = len(registros)
    if total == 0:
        return []
    contagem = Counter(
        (r.get(campo) or "Não informado").strip() or "Não informado"
        for r in registros
    )
    return [
        {
            "opcao": opcao,
            "qtd": qtd,
            "pct": round((qtd / total) * 100, 1),
        }
        for opcao, qtd in contagem.most_common()
    ]


def agrupar_texto_livre(registros, campo, limite=15):
    contagem = Counter(
        (r.get(campo) or "").strip()
        for r in registros
        if (r.get(campo) or "").strip()
    )
    return [{"texto": texto, "qtd": qtd} for texto, qtd in contagem.most_common(limite)]


def main():
    registros = ler_csv(ARQUIVO_CSV)
    validos, suspeitos, ranking_anomalias, pontos_gps = auditar_fraudes(registros)

    resultados = {
        "cliente": "Moriá Pesquisas",
        "municipio": "Duque Bacelar - MA",
        "resumo": {
            "total_coletado": len(registros),
            "entrevistas_validas": len(validos),
            "entrevistas_suspeitas": len(suspeitos),
            "taxa_validacao_pct": round((len(validos) / len(registros)) * 100, 1) if registros else 0.0,
        },
        "distribuicoes": {
            chave: {
                "titulo": titulo,
                "dados": calcular_percentuais(validos, chave),
            }
            for chave, titulo in COLUNAS_DISTRIBUICAO.items()
        },
        "abertas": {
            "q7_problema": agrupar_texto_livre(validos, "q7_problema"),
            "q8_espontanea": agrupar_texto_livre(validos, "q8_espontanea"),
        },
        "auditoria": {
            "ranking_anomalias": ranking_anomalias,
            "pontos_gps": pontos_gps,
        },
        "registros_validos": validos,
    }

    ARQUIVO_SAIDA.write_text(
        json.dumps(resultados, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[ok] {ARQUIVO_SAIDA} gerado com {len(validos)} válidas e {len(suspeitos)} suspeitas.")


if __name__ == "__main__":
    main()
