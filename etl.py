import csv
import datetime
import psycopg2
from pygrametl.datasources import CSVSource
from pygrametl.tables import CachedDimension, FactTable
from pygrametl import ConnectionWrapper


# -----------------------------
# 1. Connexion PostgreSQL
# -----------------------------
pgconn = psycopg2.connect(
    host="localhost",
    dbname="projet_BI",
    user="postgres",
    password="admin123"   
)

# pygrametl doit wrapper cette connexion
connection = ConnectionWrapper(pgconn)


# -----------------------------
# 2. Définition des dimensions
# -----------------------------
fournisseur_dim = CachedDimension(
    name='dw.dim_fournisseur',
    key='id_fournisseur',
    attributes=['code_fournisseur_source', 'nom_fournisseur', 'adresse_fournisseur'],
    lookupatts=['code_fournisseur_source'],
    targetconnection=connection
)

pays_dim = CachedDimension(
    name='dw.dim_pays',
    key='id_pays',
    attributes=['code_pays_source', 'libelle_pays'],
    lookupatts=['code_pays_source'],
    targetconnection=connection
)

date_dim = CachedDimension(
    name='dw.dim_date',
    key='id_date',
    attributes=['date_complete', 'annee', 'mois', 'jour', 'trimestre', 'jour_semaine'],
    lookupatts=['date_complete'],
    targetconnection=connection
)

temps_dim = CachedDimension(
    name='dw.dim_temps',
    key='id_temps',
    attributes=['heure', 'minute', 'seconde', 'moment_jour'],
    lookupatts=['heure', 'minute', 'seconde'],
    targetconnection=connection
)


# -----------------------------
# 3. Table de faits
# -----------------------------
fact_cmd = FactTable(
    name='dw.fact_commande_fournisseur',
    keyrefs=[
        'id_fournisseur',
        'id_pays_fournisseur',
        'id_pays_livraison',
        'id_date_livraison',
        'id_temps_livraison'
    ],
    measures=['qte', 'prix_commande', 'montant_total'],
    targetconnection=connection
)


# -----------------------------
# 4. Chargement du CSV
# -----------------------------
with open('Projet3.csv', 'r', encoding='utf-8') as f:
    source = CSVSource(f, delimiter=';')

    for row in source:
        if row['DateLivraison'].strip() == '':
            continue

        # Date
        d = datetime.datetime.strptime(row['DateLivraison'], "%d/%m/%Y %H:%M")

        date_key = date_dim.ensure({
            'date_complete': d.date(),
            'annee': d.year,
            'mois': d.month,
            'jour': d.day,
            'trimestre': (d.month - 1) // 3 + 1,
            'jour_semaine': d.strftime('%A')
        })

        # Temps
        temps_key = temps_dim.ensure({
            'heure': d.hour,
            'minute': d.minute,
            'seconde': 0,
            'moment_jour': "Matin" if d.hour < 12 else "Soir"
        })

        # Pays fournisseur
        pays_f_key = pays_dim.ensure({
            'code_pays_source': row['idPays'],
            'libelle_pays': 'Unknown'
        })

        # Pays livraison
        pays_l_key = pays_dim.ensure({
            'code_pays_source': row['idPaysLivraison'],
            'libelle_pays': 'Unknown'
        })

        # Fournisseur
        fournisseur_key = fournisseur_dim.ensure({
            'code_fournisseur_source': row['id'],
            'nom_fournisseur': row['NomFournisseur'],
            'adresse_fournisseur': row['AddressFournisseur']
        })

        # Faits
        fact_cmd.insert({
            'id_fournisseur': fournisseur_key,
            'id_pays_fournisseur': pays_f_key,
            'id_pays_livraison': pays_l_key,
            'id_date_livraison': date_key,
            'id_temps_livraison': temps_key,
            'qte': float(row['Qte']),
            'prix_commande': float(row['PrixCommande']),
            'montant_total': float(row['Qte']) * float(row['PrixCommande'])
        })


# -----------------------------
# 5. Commit + Close
# -----------------------------
connection.commit()
connection.close()