# evocrypto

MVP non commercial d’analyse des associations entre les titres d’actualités et l’évolution des cours de cryptomonnaies.

## Fonctionnalités

- construction de CSV normalisés depuis des fichiers CryptoDataDownload, des URLs de prix et des flux RSS/Atom ;
- import de prix horaires au format CSV normalisé ou CryptoDataDownload ;
- import d’articles en JSONL, JSON ou CSV ;
- extraction de mots, bigrammes, domaines et entités dans les titres ;
- calcul de rendements futurs sans utiliser de cours postérieurs à la publication pour la base ;
- split chronologique avec purge des labels qui chevauchent la période de test ;
- associations statistiques et classification naïve de Bayes ;
- rapport JSON lisible par machine.

La commande `build-csv` prépare les fichiers d’entrée. La sélection automatique du top 10 et la validation sur cinq ans de données réelles restent à implémenter.

## Installation

Python 3.11 ou supérieur est requis.

```bash
python -m pip install -e .
```

## Formats d’entrée

### Prix

Format normalisé, avec une ligne par cours :

```csv
timestamp,symbol,close
2024-01-01T00:00:00Z,BTC,100
2024-01-01T01:00:00Z,BTC,110
```

Par défaut, `timestamp` correspond à l’heure de clôture de la bougie en UTC. Les paires sont normalisées : `BTCUSDT`, `BTC-USD` ou `BTC/USD` deviennent `BTC`.

Les fichiers CryptoDataDownload avec les colonnes `Date`, `Open`, `High`, `Low`, `Close`, `Volume` sont également acceptés. Le symbole peut être déduit du nom du fichier, par exemple `binance_BTCUSDT_1h.csv` pour BTC.

Si `Date` correspond au début de la bougie horaire, utilisez `--price-time start` pour la convertir en heure de clôture. Si elle correspond déjà à la clôture, utilisez `--price-time close`.

### Articles

Format JSONL :

```json
{"timestamp":"2024-01-01T00:30:00Z","title":"Hack Bitcoin","symbols":["BTC"],"source":"Exemple","url":"https://example.com"}
```

`symbols` est facultatif. Si le champ est absent ou vide, l’article est associé à tous les symboles chargés. Les formats JSON (liste ou objet avec une clé `articles`) et CSV sont aussi acceptés. Dans un CSV, utilisez de préférence `|` pour séparer plusieurs symboles.

## Construction des CSV

La commande `build-csv` peut créer les deux fichiers, ou seulement l’un d’eux. Par exemple :

```bash
evocrypto build-csv \
  --price-file raw/binance_BTCUSDT_1h.csv \
  --news-feed https://example.com/feed.xml \
  --prices-output data/prices.csv \
  --news-output data/articles.csv
```

Remplacez les chemins et l’URL par vos sources. Les options sont répétables :

- `--price-file` pour un CSV de prix local ;
- `--price-url` pour télécharger directement un CSV de prix ;
- `--news-feed` pour un flux RSS/Atom distant ou un fichier XML local ;
- `--prices-output` et `--news-output` pour les destinations des CSV.

Exemple avec un téléchargement direct de prix :

```bash
evocrypto build-csv \
  --price-url https://example.com/binance_BTCUSDT_1h.csv \
  --prices-output data/prices.csv \
  --price-time start
```

Par défaut, `build-csv` utilise `--price-time start`, adapté aux dates de début de bougie de CryptoDataDownload. Utilisez `--price-time close` pour des timestamps normalisés ou des bougies déjà clôturées. L’option `--symbol BTC` filtre les prix et peut être répétée.

Le CSV de prix produit les colonnes `timestamp,symbol,close`. Le CSV d’articles produit `timestamp,title,symbols,source,url`. Les articles collectés depuis RSS/Atom ont actuellement `symbols` vide : complétez cette colonne avec `BTC|ETH`, par exemple, pour les associer à des cryptos précises. Sans tag, ils sont associés à tous les symboles lors de l’analyse.

Les téléchargements utilisent un timeout de 30 secondes par défaut, modifiable avec `--timeout`. Vérifiez les conditions d’utilisation et la licence de chaque source distante.

## Exemple d’analyse

Les fichiers `examples/` contiennent des données synthétiques, sans donnée réelle ni conseil financier.

```bash
PYTHONPATH=src python -m evocrypto analyze \
  --prices examples/prices.csv \
  --news examples/articles.jsonl \
  --price-time close \
  --horizon-hours 1 \
  --min-count 1
```

Pour analyser les CSV produits par `build-csv`, utilisez leurs chemins avec `--prices` et `--news`.

Pour une installation via le script `evocrypto`, remplacez la première ligne par `evocrypto analyze`.

## Méthodologie

Pour chaque article :

1. la base est le dernier close strictement antérieur à la publication ;
2. la cible est le premier close disponible à ou après `publication + horizon` ;
3. le rendement est `(cible / base - 1) * 100` ;
4. le label est `up`, `down` ou `flat` selon le seuil configuré.

Le split est chronologique par symbole. Les observations d’apprentissage dont la cible arrive après le début du test sont purgées. Les associations sont calculées uniquement sur l’apprentissage. Le modèle naïf de Bayes ne retient que les labels `up` et `down`.

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Limites

- Les associations ne démontrent pas une causalité.
- Les petits échantillons et les tests multiples peuvent produire des résultats trompeurs.
- La sélection automatique du top 10 par capitalisation et la validation sur cinq ans de données réelles restent à implémenter.
- Les articles RSS/Atom ne sont pas encore tagués automatiquement par cryptomonnaie.
- Vérifiez les conditions d’utilisation des données. CryptoDataDownload publie des données sous [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) pour un usage non commercial avec attribution et partage à l’identique ; consultez [leur page de données](https://www.cryptodatadownload.com/data/).
