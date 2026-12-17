####### BIBS ORDERED FOR DISPLAYING KOHA ITEMS ###################
##################################################################
## 02/03/2026 : ajout de la bibliothèque Draguignan et modification des noms des bibliothèques
## 12/10/2026 : réservations sans navette pour Draguignan
## 17/12/2026 : masquage de certain exemplaires


BIBS_ORDER = {'LASH': 1,
                'DROIT': 2,
                "SJA": 3,
                'SCIEN': 4,
                'MEDP': 5,
                'STAPS': 6,
                'LCSOPHIA': 7,
                'GEORGEV': 8,
                'LIEGEARD': 9,
                'DRAGUIGNAN': 10,
                'BIUTF': 11,
                'BIUTM': 12,
                'BIUTC': 13,
                'VA': 14,
                'OCANI': 15,
                'OCAVV': 16,
                'OCASA': 17,
                'JAD': 18,
                'LIRCE': 19,
                'CMMC': 20,
                'BCL': 21
                }
BIBS_ORDER_BY_LABEL = {"BU Carlone": 1,
                "BU Trotabas": 2,
                "BU Saint-Jean d’Angély": 3,
                "BU Valrose": 4,
                "BU Pasteur": 5,
                "BU STAPS": 6,
                "Learning Center SophiaTech": 7,
                "BU INSPE George V": 8,
                "BU INSPE Liégeard ": 9,
                "BU INSPE Draguignan ": 10,
                "Bibliothèque de l’IUT Fabron": 11,
                "Bibliothèque de l’IUT de Menton": 12,
                "Bibliothèque de l’IUT de Cannes": 13,
                "Bibliothèque de la Villa Arson": 14,
                "OCANI": 15,
                "OCAVV": 16,
                "OCASA": 17,
                "JAD": 18,
                "LIRCE": 19,
                "CMMC": 20,
                "BCL": 21
                }

#### exemplaires masqués : reprise de la syspref Koha OpacHiddenItems ####
#### filtrage nécessaire si on utilise une route privée de l'API ####
hidden_ccode = ['PC','PCPL','PCPP','TAB','PMAT','CA','ISSUE','ISSBD']
hidden_location = ['CM','ES']
hidden_notforloan = [-1,-2,1]
hidden_itemlost = [1,2,3,4,5,6,7,8]
hidden_withdrawn = [1,2,3,4,5,6]

####### RULES FOR DISPLAYING RESERVATION BUTTON ###################
##################################################################
## TODO : activer la navette pour les jeux
RESANAVETTE_BIBS_TRUE = ['SCIEN','MEDP','LASH', 'DROIT','SJA', 'STAPS', 'LCSOPHIA', 'BIUTF', 'GEORGEV', 'LIEGEARD']
RESA_BIBS_TRUE = ['LJAD', 'BIUTC', 'BIUTM', 'DRAGUIGNAN']
RESA_CODES_PRET_TRUE = ['NOR', 'COU']
