"""Gera as malhas simplificadas do mapa do painel (app/dados/*.geojson) a partir das malhas do IBGE de 2025.

    docker compose exec jupyter python app/preparar_malhas.py

O painel publicado não tem acesso à pasta data/ (fora do Git), então leva as malhas simplificadas junto: a dos
municípios com tolerância de 0,02 grau (~2 km) e coordenadas com 3 casas, e a das UFs com 0,05 grau.
"""

from pathlib import Path

import geopandas as gpd

RAIZ = Path(__file__).resolve().parents[1]
MALHAS = RAIZ / "data" / "bronze" / "referencias" / "malhas_ibge_2025"
SAIDA = RAIZ / "app" / "dados"


def gerar(zip_nome: str, coluna: str, nome: str, tolerancia: float) -> None:
    gdf = gpd.read_file("zip://" + (MALHAS / zip_nome).as_posix())[[coluna, "geometry"]]
    gdf = gdf.rename(columns={coluna: "codigo"})
    gdf["codigo"] = gdf["codigo"].astype(str)
    gdf["geometry"] = gdf.geometry.simplify(tolerancia, preserve_topology=True)
    destino = SAIDA / f"{nome}.geojson"
    gdf.to_file(destino, driver="GeoJSON", COORDINATE_PRECISION=3)
    print(f"{destino.relative_to(RAIZ)}: {len(gdf)} polígonos, {destino.stat().st_size / 2**20:.1f} MB")


if __name__ == "__main__":
    SAIDA.mkdir(parents=True, exist_ok=True)
    gerar("BR_Municipios_2025.zip", "CD_MUN", "municipios", 0.02)
    gerar("BR_UF_2025.zip", "SIGLA_UF", "ufs", 0.05)
