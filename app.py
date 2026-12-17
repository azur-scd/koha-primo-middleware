from flask import Flask, jsonify, abort, render_template,url_for,request,session, redirect, send_from_directory, Response, Blueprint
from flask_restful import Resource, reqparse
from flask_restful_swagger_2 import Api, swagger, Schema
from flask_json import FlaskJSON, json_response
from flask_cors import CORS
import os
import requests
import json
import datetime
import math
import time
import locale
from dotenv import dotenv_values
import sys
import logging
from typing import Any, Iterable, Mapping, Sequence
import mappings # fichier de mapping propre à l'application
import config # fichier de config propre à l'application


# Récupère les informations dans le fichier .env (présent en local, pas dans le dépot git)
env: dict[str, str | None] = dotenv_values(".env")

#logging.basicConfig(filename='debug.log', level=logging.DEBUG)
#logging.basicConfig(filename='record.log', level=logging.INFO)

app: Flask = Flask(__name__)
if __name__ != '__main__':
   gunicorn_logger: logging.Logger = logging.getLogger('gunicorn.error')
   app.logger.handlers = gunicorn_logger.handlers
   app.logger.setLevel(gunicorn_logger.level)
# voir https://trstringer.com/logging-flask-gunicorn-the-manageable-way/

cors: CORS = CORS(app, resources={r"/api/*": {"origins": "*"}})

# Récupération des variables du fichier .env
port: str | None = env['APP_PORT']
host: str | None = env['APP_HOST']
api_version: str | None = env['API_VERSION']
api_version_dev: str | None = env['API_VERSION_DEV'] # non utilisé
url_subpath: str | None = env['URL_SUBPATH']
prod_koha_api_public: str | None = env["PROD_KOHA_API_PUBLIC"]
prod_koha_api_prive: str | None = env["PROD_KOHA_API_PRIVE"]
use_private_route: str | None = env.get("USE_PRIVATE_ROUTE", "") # si vaut 1, on utilise une route privée

# Récupération des variables d'environnement (id et clé du compte servant à se connecter pour utiliser la route privée de l'API)
# Si non fournis, on ne pourra pas utiliser la route privée, indépendamment de use_private_route
# Si le jeton n’est pas en cache — ou s’il a expiré — et que client_id ou client_secret est vide, la fonction journalise un avertissement puis lève une RuntimeError. L’appel aux exemplaires n’est pas effectué, il n’y a pas de repli vers la route publique, et l’erreur non interceptée entraîne normalement une réponse HTTP 500.
# Si un jeton valide est déjà en cache, il peut encore être utilisé jusqu’au renouvellement ; l’absence d’identifiants sera alors détectée au moment où le renouvellement sera nécessaire.
client_id: str = os.environ.get('API_KOHA_CLIENT_ID','')
client_secret: str = os.environ.get('API_KOHA_CLIENT_SECRET','')

# Jeton d'authentification Oauth pour utiliser une route privée
koha_oauth_token: str | None = None
koha_oauth_token_expires_at: float = 0.0

# Récupération des mappings (type de prêts, bibliothèques, localisations)
mapping_codes_types_pret: dict[str, str] = mappings.MAPPING_CODES_TYPES_PRET
mapping_bibs: dict[str, str] = mappings.MAPPING_BIBS
mapping_locs: dict[str, str] = mappings.MAPPING_LOCS

# Récupération de la configuration (ordre des bibliothèques à afficher, etc)
bibs_order: dict[str, int] = config.BIBS_ORDER
bibs_order_by_label: dict[str, int] = config.BIBS_ORDER_BY_LABEL # pas utilisé
resanavette_bibs_true: list[str] = config.RESANAVETTE_BIBS_TRUE
resa_bibs_true: list[str] = config.RESA_BIBS_TRUE
resa_codes_pret_true: list[str] = config.RESA_CODES_PRET_TRUE
hidden_ccode: list[str] = config.hidden_ccode
hidden_location: list[str] = config.hidden_location
hidden_notforloan: list[int] = config.hidden_notforloan
hidden_itemlost: list[int] = config.hidden_itemlost
hidden_withdrawn: list[int] = config.hidden_withdrawn

# Bascule la locale en français pour affichage correct des dates
locale.setlocale(locale.LC_TIME, 'fr_FR.UTF-8')

# FIXME Il y a sans doute moyen de faire plus simple
# cette classe sert à s'assurer que les fichiers statiques Flask (js, css, html) soient bien servis par des urls avec le subpath /koha-primo-middleware/ et non vers /
# The ReverseProxied class is a middleware for a WSGI application that handles reverse proxy headers.
# It dynamically adapts Flask converted url of static files (/static/js...) + templates html href
# links according to the url app path after the hostname (set in .env)
# Voir https://stackoverflow.com/questions/30743696/create-proxy-for-python-flask-application
# Voir aussi https://trysten.github.io/2020/11/25/flask_behind_apache_reverseproxy.html ; https://dlukes.github.io/flask-wsgi-url-prefix.html ; https://www.it-connect.fr/mise-en-place-dun-reverse-proxy-apache-avec-mod_proxy/
# Transmet à Gunicorn des variables d'environnements : SCRIPT_NAME, PATH_INFO, wsgi.url_scheme, HTTP_HOST
# SCRIPT_NAME vaudra URL_SUBPATH défini dans le .env (ex: "/koha-primo-middleware")
class ReverseProxied(object):
    """Adapte l'environnement WSGI lorsque l'application est derrière un proxy.

    Args:
        app: Application WSGI enveloppée par ce middleware.
        script_name: Préfixe de chemin utilisé pour monter l'application.
        scheme: Schéma d'URL transmis par le proxy, par exemple `https`.
        server: Nom d'hôte transmis par le proxy.
    """

    def __init__(
        self,
        app: Any,
        script_name: str | None = None,
        scheme: str | None = None,
        server: str | None = None,
    ) -> None:
        """Initialise le middleware avec l'application WSGI et les paramètres proxy.

        Args:
            app: Application WSGI à envelopper.
            script_name: Préfixe de chemin de l'application, s'il existe.
            scheme: Schéma d'URL fourni par le proxy, s'il existe.
            server: Nom d'hôte fourni par le proxy, s'il existe.
        """
        self.app: Any = app
        self.script_name: str | None = script_name
        self.scheme: str | None = scheme
        self.server: str | None = server

    def __call__(
        self, environ: dict[str, Any], start_response: Any
    ) -> Iterable[bytes]:
        """Adapte l'environnement WSGI puis transmet la requête à l'application.

        Args:
            environ: Environnement WSGI de la requête.
            start_response: Fonction WSGI qui démarre la réponse HTTP.

        Returns:
            L'itérable de réponse retourné par l'application WSGI enveloppée.
        """
        if (
            script_name := environ.get('HTTP_X_SCRIPT_NAME', '')
            or self.script_name
        ):
            environ['SCRIPT_NAME'] = script_name
            path_info = environ['PATH_INFO']
            if path_info.startswith(script_name):
                environ['PATH_INFO'] = path_info[len(script_name):]
        if scheme := environ.get('HTTP_X_SCHEME', '') or self.scheme:
            environ['wsgi.url_scheme'] = scheme
        if server := environ.get('HTTP_X_FORWARDED_SERVER', '') or self.server:
            environ['HTTP_HOST'] = server
        return self.app(environ, start_response)

FlaskJSON(app)
api: Api = Api(app, title='SCD-UCA Middleware Koha-Primo', api_version='1.0', api_spec_url='/api/swagger', base_path=f'{host}:{port}')
app.wsgi_app = ReverseProxied(app.wsgi_app, script_name=url_subpath)

@api.representation('application/json')
def output_json(data: object, code: int) -> Response:
    return json_response(data_=data, status_=code)

################ HELPERS FUNCTIONS ######################
#########################################################

def convert_to_french_date(date_string: str) -> str:
    # Convert the date string to a datetime object
    date = datetime.datetime.strptime(date_string, '%Y-%m-%d')
    return date.strftime('%d %B %Y')

def resa_button_rules(items: Sequence[Mapping[str, object]]) -> str:
    """Détermine le libellé du bouton de réservation à afficher.

    Args:
        items: Itérable d'exemplaires Koha contenant les champs
            `home_library_id` et `item_type_id`.

    Returns:
        Le libellé de réservation applicable, ou `"no button"` si aucune
        option ne s'applique.
    """
    libraries = [x.get('home_library_id') for x in items]
    codes_pret = [x.get('item_type_id') for x in items]
    if any(x in libraries for x in resanavette_bibs_true) & any(
        x in codes_pret for x in resa_codes_pret_true
    ):
        return "Réservation/Navette interBU"
    elif (
        all(x not in libraries for x in resanavette_bibs_true)
        & any(x in libraries for x in resa_bibs_true)
        & any(x in codes_pret for x in resa_codes_pret_true)
    ):
        return "Réservation"
    else:
        return "no button"

def filter_hidden_items(items: list[dict[str, object]]) -> list[dict[str, object]]:
    """Écarte les exemplaires correspondant aux règles de masquage Koha."""
    return [
        item
        for item in items
        if not (
            item.get("collection_code") in hidden_ccode
            or item.get("location") in hidden_location
            or item.get("not_for_loan_status") in hidden_notforloan
            or item.get("lost_status") in hidden_itemlost
            or item.get("withdrawn") in hidden_withdrawn
        )
    ]

def extract_koha_item(item: dict[str, Any]) -> dict[str, object]:
    """Transforme un exemplaire Koha en données simplifiées pour l'interface.

    La fonction calcule la disponibilité et traduit les codes de bibliothèque,
    de localisation et de type de prêt à l'aide des mappings de l'application.
    Elle conserve également la cote et la description de périodique lorsqu'elles
    sont présentes.

    Args:
        item: Dictionnaire d'exemplaire Koha contenant les champs utilisés par
            la fonction, notamment `biblio_id`, `checked_out_date`,
            `holding_library_id`, `home_library_id`, `location`,
            `callnumber`, `item_type_id`, `serial_issue_number` et
            `not_for_loan_status`.

    Returns:
        Dictionnaire simplifié contenant l'identifiant bibliographique, la
        disponibilité et les informations d'exemplaire destinées à l'interface.

    Raises:
        KeyError: Si un champ Koha requis est absent de `item`.
        ValueError: Si une date de retour ne respecte pas le format `%Y-%m-%d`.
    """
    # TODO vérifier le fonctionnement de checked out date
    # TODO revoir la détection des périodiques (ne plus s'appuyer sur HDL dans le code barre)
    # Exemple de réponse de la route publique de l'API Koha biblios/{biblio_id}/items (Koha 24.11)
    # [{"acquisition_date":"2009-11-04",
    # "acquisition_source": null,
    # "biblio_id":402754,               => biblionumber. Utilisé
    # "bookable": false,
    # "call_number_sort": "330_155000000000000_6_SEN",
    # "call_number_source": null,
    # "callnumber":"330.155 6 SEN",     => cote. Utilisé
    # "checked_out_date":null,          => date de prêt. Utilisé
    # "checkouts_count": 5,
    # "coded_location_qualifier": null,
    # "collection_code": "L",           => Nouveau! A UTILISER
    # "copy_number":null,
    # "damaged_date": null,
    # "damaged_status":0,
    # "effective_bookable": false,
    # "effective_item_type_id":"NOR",
    # "effective_not_for_loan_status":0,
    # "exclude_from_local_holds_priority": false,
    # "extended_subfields": "\u003C?xml version=\"1.0\" encoding=\"UTF-8\"?\u003E\n\u003Ccollection\n  xmlns:xsi=\"http://www.w3.org/2001/XMLSchema-instance\"\n  xsi:schemaLocation=\"http://www.loc.gov/MARC21/slim http://www.loc.gov/standards/marcxml/schema/MARC21slim.xsd\"\n  xmlns=\"http://www.loc.gov/MARC21/slim\"\u003E\n\n\u003Crecord\u003E\n  \u003Cleader\u003E         a              \u003C/leader\u003E\n  \u003Cdatafield tag=\"999\" ind1=\" \" ind2=\" \"\u003E\n    \u003Csubfield code=\"P\"\u003Eachat\u003C/subfield\u003E\n  \u003C/datafield\u003E\n\u003C/record\u003E\n\n\u003C/collection\u003E",
    # "external_id":"0962065252",        => code-barre. Utilisé
    # "holding_library_id":"SJA",        => bibliothèque effective (<> bibliothèque d'appartenance en cas de transfert). Utilisé
    # "holds_count": null,
    # "home_library_id":"SJA",           => bibliothèque d'appartenance. Utilisé
    # "internal_notes": null,
    # "inventory_number": "29589-12-A",
    # "item_id":731974,
    # "item_type_id":"NOR",              => type de prêt. Utilisé
    # "last_checkout_date": "2018-09-11",
    # "last_seen_date": "2025-07-07T00:00:00+02:00",
    # "localuse": null,
    # "location":"ECO",                  => localisation. Utilisé
    # "lost_date": null,
    # "lost_status":0,
    # "materials_notes": null,
    # "new_status": null,
    # "not_for_loan_status":0,           => statut exclu du prêt. Utilisé pour repérer les états de collection. A REVOIR?
    # "permanent_location": "ECO",
    # "public_notes":null,
    # "purchase_price": null,
    # "renewals_count": null,
    # "replacement_price": null,
    # "replacement_price_date": "2023-02-21",
    # "restricted_status":null,
    # "serial_issue_number":null,        => description. Utilisé
    # "shelving_control_number": null,
    # "timestamp": "2025-07-11T09:02:59+02:00",    
    # "uri":null,
    # "withdrawn_date": null
    # "withdrawn":0}]
    
    result = {'biblio_id': item['biblio_id']}
    # s'il n'y a pas de date de retour et si le doc n'est pas en transfert -> disponible
    if (item['checked_out_date'] is None) & (item["holding_library_id"] == item["home_library_id"]):
        result['availability'] = 'Disponible'
    # s'il n'y a pas de date de retour et si le doc est en transfert -> indisponible
    elif (item['checked_out_date'] is None) & (item["holding_library_id"] != item["home_library_id"]):
        result['availability'] = 'Indisponible : en transit'
    # sinon (ie s'il y a une date de retour) -> indisponible
    #elif item['checked_out_date'] is not None:
    else:
        checked_out_date = convert_to_french_date(item['checked_out_date'])
        result['availability'] = f'Indisponible : emprunté (Retour le {checked_out_date})'
    # Bibliothèque
    if (item["home_library_id"] is None):
        result["home_library_id"] = "BIB INCONNUE"
        app.logger.warning("ERREUR : Code bibliothèque vide")
    elif (item["home_library_id"] not in mapping_bibs):
        result["home_library_id"] = item["home_library_id"] 
        app.logger.warning("ERREUR : Code bibliothèque introuvable dans le fichier de mapping : "+item["home_library_id"])
    else:    
        result["home_library_id"] = mapping_bibs[item["home_library_id"]]
    # Localisation
    if (item["location"] is None):
        result["location"]  = "LOCALISATION INCONNUE"
        app.logger.warning("ERREUR : Code localisation vide")
    elif (item["location"] not in mapping_locs):
        result["location"] = item["location"]
        app.logger.warning("ERREUR : Code localisation introuvable dans le fichier de mapping : "+item["location"])
    else:    
        result["location"] = mapping_locs[item["location"]]
    # Cote
    if item["callnumber"] is not None:
        result["callnumber"] = item["callnumber"]
    # Type de prêt
    if (item["item_type_id"] is None):
        result["loan_type"] = "TYPE DE PRET INCONNU"
        app.logger.warning("ERREUR : Type de prêt vide")
    elif (item["item_type_id"] not in mapping_codes_types_pret):
        result["loan_type"] = item["item_type_id"]
        app.logger.warning("ERREUR : Type de prêt introuvable dans le fichier de mapping : "+item["item_type_id"])
    else:    
        result["loan_type"] = mapping_codes_types_pret[item["item_type_id"]]
    # si pério on affiche l' état de coll ; si monographie on affiche la description
    if (item["serial_issue_number"] is not None) & (item["not_for_loan_status"] == 2) :
        result["serial_issue_number"] = f"Etat de collection : {item['serial_issue_number']}"
    elif item["serial_issue_number"] is not None:
        result["serial_issue_number"] =  item["serial_issue_number"]
    return result

def getkoha_oauth_token() -> str:
    """Récupère un jeton OAuth Koha ou réutilise celui du cache.

    Un nouveau jeton est demandé avec le flux `client_credentials` si aucun
    jeton valide n'est en cache. Le jeton est renouvelé avant son expiration.

    Returns:
        Le jeton d'accès OAuth.

    Raises:
        RuntimeError: Si l'identifiant ou le secret OAuth est manquant.
        requests.RequestException: Si la requête OAuth échoue ou renvoie une
            erreur HTTP.
        ValueError: Si la réponse OAuth est invalide ou incomplète.
    """
    global koha_oauth_token, koha_oauth_token_expires_at

    now = time.monotonic()
    if koha_oauth_token and now < koha_oauth_token_expires_at:
        app.logger.info("Jeton OAuth Koha réutilisé depuis le cache")
        return koha_oauth_token

    app.logger.info("Demande d'un jeton OAuth à Koha")
    if not client_id or not client_secret:
        app.logger.warning(
            "Jeton OAuth Koha non demandé : identifiants client manquants"
        )
        raise RuntimeError(
            "Les variables API_KOHA_CLIENT_ID et API_KOHA_CLIENT_SECRET doivent être définies"
        )
    try:
        oauth_url = f"{prod_koha_api_prive.rstrip('/')}/oauth/token"
        response = requests.post(
            oauth_url,
            data={
                'grant_type': 'client_credentials',
                'client_id': client_id,
                'client_secret': client_secret,
            },
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        status_code = error.response.status_code if error.response is not None else "inconnu"
        app.logger.error("Échec de la demande de jeton OAuth Koha (HTTP %s)", status_code)
        raise
    try:
        token_data = response.json()
    except ValueError:
        app.logger.error("Réponse OAuth Koha invalide : JSON illisible")
        raise

    if not isinstance(token_data, dict):
        app.logger.error("Réponse OAuth Koha invalide : objet JSON attendu")
        raise ValueError("La réponse OAuth de Koha doit être un objet JSON")

    access_token = token_data.get('access_token')
    expires_in = token_data.get('expires_in')
    if not isinstance(access_token, str) or not access_token:
        app.logger.error("Réponse OAuth Koha invalide : access_token absent ou invalide")
        raise ValueError("La réponse OAuth de Koha ne contient pas d'access_token valide")
    if (
        isinstance(expires_in, bool)
        or not isinstance(expires_in, (int, float))
        or expires_in <= 0
        or not math.isfinite(expires_in)
    ):
        app.logger.error("Réponse OAuth Koha invalide : expires_in absent ou invalide")
        raise ValueError("La réponse OAuth de Koha ne contient pas d'expires_in valide")

    refresh_margin = min(30, expires_in * 0.1)
    koha_oauth_token = access_token
    koha_oauth_token_expires_at = time.monotonic() + expires_in - refresh_margin
    app.logger.info("Jeton OAuth Koha obtenu, expiration dans %s secondes", expires_in)
    return koha_oauth_token

def request_on_koha_api(biblio_id: str | None) -> list[dict[str, object]]:
    """Récupère les exemplaires Koha associés à une notice.

    La route publique ou privée est choisie selon `use_private_route`. La
    route privée utilise un jeton OAuth Bearer.

    Args:
        biblio_id: Identifiant numérique de la notice, fourni sous forme de
            chaîne.

    Returns:
        Les exemplaires Koha, à l'exception de ceux dont la bibliothèque
        d'appartenance est `BIBEL`. Renvoie une liste vide si l'identifiant
        est invalide ou si Koha répond avec un statut autre que 200.

    Raises:
        RuntimeError: Si la route privée est activée mais que les identifiants
            OAuth sont manquants.
        requests.RequestException: Si une requête OAuth ou Koha échoue.
        ValueError: Si une réponse JSON OAuth ou Koha est invalide.
    """
    if (biblio_id is None) or not (biblio_id.isnumeric ()): 
            app.logger.warning("API Koha biblios/biblio_id/items non appellée, parametre invalide")
            return []

    if use_private_route == "1":
        route = "privée"
        url = f"{prod_koha_api_prive}biblios/{biblio_id}/items"
        headers = {"Authorization": f"Bearer {getkoha_oauth_token()}"}
    else:
        route = "publique"
        url = f"{prod_koha_api_public}biblios/{biblio_id}/items"
        headers = {}

    app.logger.info(
        "API Koha %s biblios/biblio_id/items appelée avec paramètre %s",
        route,
        biblio_id,
    )
    try:
        response = requests.request("GET", url, headers=headers)
    except requests.RequestException:
        app.logger.exception("Échec de l'appel à la route Koha %s", route)
        raise

    if response.status_code != 200:
            app.logger.warning(
                "Erreur : la route Koha %s a renvoyé le code %s",
                route,
                response.status_code,
            )
            return []
    data = json.loads(response.text)
    if hasattr(data, "error") :
            app.logger.warning("Erreur : Notice pas trouvée par l'API Koha biblios/biblio_id/items")
            return []
    items = [x for x in data if x["home_library_id"] != "BIBEL"]
    if use_private_route == "1":
        items = filter_hidden_items(items)
    return items

def flatten(l: list[list[dict[str, object]]]) -> list[dict[str, object]]:
    return [item for sublist in l for item in sublist]


################### API CLASSES ############################
############################################################

class HelloWorld(Resource):
    """Ressource Flask de vérification qui renvoie un message de bienvenue."""

    def get(self) -> Response:
        """Répond à une requête GET avec un message de bienvenue.

        Returns:
            Réponse JSON contenant le message `Hello world`.
        """
        # Default to 200 OK
        return jsonify({'msg': 'Hello world'})

class InitKohaApiPubliqueBibliosItems(Resource):
    """Ressource historique pour récupérer les exemplaires d'une notice.

    La méthode GET interroge l'API publique Koha et transforme les exemplaires
    pour l'interface. Cette ressource n'est actuellement pas enregistrée dans
    l'API (remplacée par KohaApiPubliqueBibliosItems), mais on la conserve.
    """

    @swagger.doc({
    })
    def get(self, biblio_id: str) -> Response:
        """Récupère et transforme les exemplaires d'une notice.

        Args:
            biblio_id: Identifiant de la notice Koha.

        Returns:
            Réponse JSON contenant les exemplaires transformés.
        """
        url = f"{prod_koha_api_public}biblios/{biblio_id}/items"
        response = requests.request("GET", url).text
        data = json.loads(response)
        app.logger.warning(response)
        ordered_data = sorted(data, key=lambda x: bibs_order[x.get('home_library_id')])
        # Pour inverser : sorted(data, key=lambda x: bibs_order[x.get('home_library_id')], reverse=True)
        new_data = [extract_koha_item(i) for i in ordered_data]
        return jsonify(new_data)

class KohaApiPubliqueBibliosItems(Resource):
    """Ressource Flask qui agrège les exemplaires des notices demandées.

    La méthode GET lit les identifiants dans le paramètre de requête
    `biblio_ids` et renvoie les exemplaires transformés avec le libellé du
    bouton de réservation.
    """

    @swagger.doc({
    })
    def get(self) -> Response:
        """Traite une requête GET pour les identifiants de notice fournis.

        Les identifiants sont lus dans le paramètre de requête `biblio_ids`,
        séparés par des virgules. Les valeurs non numériques sont ignorées.

        Returns:
            Réponse JSON contenant le bouton de réservation et les exemplaires,
            ou un message d'erreur si le paramètre est absent ou vide.
        """
        biblio_ids = request.args.get("biblio_ids")
        if (biblio_ids is None) or (biblio_ids == "" )  :
            app.logger.warning("Erreur : pas d'arguments")
            return jsonify ({"Erreur":"pas d'arguments"})
        valid_ids_list = [id for id in biblio_ids.split(",") if id.isnumeric ()]
# est-ce qu'on appelle pas 2 fois l'api koha?        
        datas = flatten([request_on_koha_api(id) for id in valid_ids_list])    
        app.logger.info("API middleware appellée avec parametres {}".format (valid_ids_list))
        ordered_data = sorted(datas, key=lambda x: bibs_order[x.get('home_library_id')])
        new_data = [extract_koha_item(i) for i in ordered_data]
        resa_button = resa_button_rules(datas)
        final_data = {"resa_button": resa_button, "items": new_data}
        return jsonify(final_data)
    
class DevKohaApiPubliqueBibliosItems(Resource):
    """Ressource de développement pour agréger les exemplaires de plusieurs notices.

    La réponse contient les exemplaires transformés et le libellé du bouton de
    réservation. Cette ressource n'est actuellement pas enregistrée dans l'API.
    """

    @swagger.doc({
    })
    def get(self) -> Response:
        """Traite une requête GET de développement pour plusieurs notices.

        Les identifiants sont lus dans le paramètre de requête `biblio_ids`,
        séparés par des virgules.

        Returns:
            Réponse JSON contenant le bouton de réservation et les exemplaires
            transformés.
        """
        biblio_ids = request.args.get("biblio_ids")
        datas = flatten([request_on_koha_api(id) for id in biblio_ids.split(",") if request_on_koha_api(id)])    
        ordered_data = sorted(datas, key=lambda x: bibs_order[x.get('home_library_id')])
        new_data = [extract_koha_item(i) for i in ordered_data]
        resa_button = resa_button_rules(datas)
        final_data = {"resa_button": resa_button, "items": new_data}
        return jsonify(final_data)


api.add_resource(HelloWorld, f'/api/{api_version}', f'/api/{api_version}/hello')
#api.add_resource(InitKohaApiPubliqueBibliosItems, f'/api/{api_version}/koha/biblios_items/<string:biblio_id>')
api.add_resource(KohaApiPubliqueBibliosItems, f'/api/{api_version}/koha/biblios_items')
#api.add_resource(DevKohaApiPubliqueBibliosItems, f'/api/{api_version_dev}/koha/biblios_items')

if __name__ == '__main__':
# debug=True pour les tests en local si application appelée par python app.py
    app.run(debug=True,port=port,host=host)
