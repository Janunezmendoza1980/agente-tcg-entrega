"""Resume una ejecución de recuperación sin usar servicios externos."""
import argparse
import json
from pathlib import Path


def calcular(report, umbral):
    positivos = [r for r in report['casos'] if r['caso']['tipo'] == 'referencia']
    negativos = [r for r in report['casos'] if r['caso']['tipo'] == 'ajena']

    def referencia_en(r, n):
        case = r['caso']
        return any(x['documento'] == case['documento'] and x['chunk'] in case['chunks']
                   for x in r.get('resultados', [])[:n])

    def bajo_umbral(r):
        resultados = r.get('resultados', [])
        return bool(resultados) and resultados[0]['distancia'] <= umbral

    return {
        'casos': len(report['casos']),
        'errores': sum('error_tipo' in r for r in report['casos']),
        'positivos': len(positivos),
        'referencia_top_5': sum(referencia_en(r, 5) for r in positivos),
        'referencia_top_10': sum(referencia_en(r, 10) for r in positivos),
        'ajenos': len(negativos),
        'umbral_exploratorio': umbral,
        'positivos_con_candidato_bajo_umbral': sum(bajo_umbral(r) for r in positivos),
        'ajenos_con_candidato_bajo_umbral': sum(bajo_umbral(r) for r in negativos),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archivo', type=Path)
    parser.add_argument('--umbral', type=float, default=0.35)
    args = parser.parse_args()
    print(json.dumps(calcular(json.loads(args.archivo.read_text(encoding='utf-8')), args.umbral),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
