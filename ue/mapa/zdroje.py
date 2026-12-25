"""Seznam zdrojů mapy a jejich licencí (ověřeno 24. 12. 2026 z popisu každé sady)."""

AGOL = "https://services6.arcgis.com/fUWVlHWZNxUvTUh8/arcgis/rest/services/"
BRNO1 = "https://gis.brno.cz/ags1/rest/services/"
BRNO2 = "https://gis.brno.cz/ags2/rest/services/"
ITEM = "https://www.arcgis.com/home/item.html?id="

# jméno: (vrstva ArcGIS, atributy, licence, popis sady na data.brno.cz)
VEKTORY = {
    "plochy_zelene": (AGOL + "plochy_zelene/FeatureServer/0", "druh_bio_kod",
                      "CC BY 4.0", ITEM + "0ef4ad054bdd45f1bc985e32debbbce3"),
    "technicke_prvky": (AGOL + "pasport_zelene_tech_prvky/FeatureServer/0", "druh_bio_kod",
                        "CC BY 4.0", ITEM + "bc0517d480a248bca1385e8423a3143d"),
    "stromy_kere": (AGOL + "stromy_kere/FeatureServer/0", "druh_bio_kod,nazev,nazev_cz",
                    "CC BY 4.0", ITEM + "1c69f0c46f624344a22535860cfa5a0b"),
    "lampy": (BRNO1 + "ODAE/ODAE_street_lights/FeatureServer/0",
              "typ_sv__místa,typ_stožáru,počet_svítidel",
              "CC BY 4.0", ITEM + "462d3e4e68984538a29e715a885d770e"),
    "mobiliar_nabytek": (AGOL + "mobiliar_nabytek_a_vybaveni/FeatureServer/0",
                         "typ_tid,delka,sirka,vyska,uhel,material_tid",
                         "CC BY 4.0", ITEM + "80dc1fe2e49d495bb494a3ecd6c81b9e"),
    "mobiliar_doprava": (AGOL + "mobiliar_doprava/FeatureServer/0", "typ_tid",
                         "CC BY 4.0", ITEM + "05070efcfbe945b28c68df4b3660786d"),
    "mobiliar_jine": (AGOL + "mobiliar_jine/FeatureServer/0", "typ_tid,popis",
                      "CC BY 4.0", ITEM + "38c94ecf5fc0470db4904dc5dd4d580c"),
    "mobiliar_hriste": (AGOL + "mobiliar_hriste/FeatureServer/0", "typ_tid",
                        "CC BY 4.0", ITEM + "565559d655a14600ab86ad7d272ea7da"),
    "mobiliar_voda": (AGOL + "mobiliar_vodni_prvky/FeatureServer/0", "typ_tid",
                      "CC BY 4.0", ITEM + "fbd9bfb2c1bb405c921345324dfd98e5"),
    "kose": (AGOL + "odpadkove_kose/FeatureServer/0", "typ_odpadkove_kose",
             "CC BY 4.0", ITEM + "b394fb376f864fd5b9c54ef6110d8f50"),
    "kontejnery": (AGOL + "kontejnery_separovany/FeatureServer/0", "komodita_odpad_separovany,objem",
                   "CC BY 4.0", ITEM + "64a09d235e70425f9cff6b3f0bc4cb95"),
    "hroby": (AGOL + "hrobova_mista/FeatureServer/0", "podtyp",
              "CC BY 4.0", ITEM + "3de6c434ce054e189b35c28b593e49ee"),
    "pruzkum_budov": (BRNO1 + "Hosted/KAM_pruzkum_budov_OD_WGS_Projekt/FeatureServer/0",
                      "kod_ruian,npodl,strpodl,strecha,np1_1f,np1_2f,np1_3f,np1_4f,np1_5f,np2_1f",
                      "CC BY 4.0", ITEM + "d3afcb7538e04a258353a56e9e94b9cd"),
    "maloobchod2021": (BRNO1 + "Hosted/KAM_Pruzkum_Maloobchodu_2021/FeatureServer/0",
                       "sortiment,zbozi_typ,sluzba_typ,objekt,plocha,od_vd,do_vd,od_so,do_so,od_ne,do_ne,automat",
                       "CC BY", ITEM + "86123d7416fe45318a0767da530ab9f3"),
    "parkovaci_domy": (AGOL + "carparks_live1/FeatureServer/0", "name,capacity,Latitude,Longitude",
                       "CC BY", ITEM + "d6c4f8fbcf0544a8b4ffd41570044a8f"),
    # sady pod CC BY-SA: odvozené vrstvy se vydávají pod stejnou licencí
    "chodniky": (AGOL + "chodniky/FeatureServer/0", "uklid",
                 "CC BY-SA 4.0", ITEM + "388a671c5bdb43dba171cc207dbb0657"),
    "prechody": (AGOL + "prechody_pro_chodce/FeatureServer/0", "",
                 "CC BY-SA 4.0", ITEM + "23a4cf93f04641d4902ea57697bc8377"),
    "placene_stani": (AGOL + "useky_placeneho_stani/FeatureServer/0", "",
                      "CC BY-SA 4.0", ITEM + "9a2eda1b0c604886b0dd1eb548fb351b"),
}

DMT = BRNO1 + "OMI/OMI_DMT_2019_elevation/ImageServer/exportImage"       # CC BY 4.0
DMP = BRNO2 + "OMI/OMI_DMP/ImageServer/exportImage"                      # CC BY 4.0
MOSTY3D = ("https://tiles.arcgis.com/tiles/fUWVlHWZNxUvTUh8/arcgis/rest/services/"
           "3D_model_most%C5%AF_2017/SceneServer/layers/0")              # CC BY 4.0
ORTHO = "https://ags.cuzk.gov.cz/arcgis1/rest/services/ORTOFOTO/MapServer/export"    # ČÚZK, CC BY 4.0
DMR5G = "https://ags.cuzk.gov.cz/arcgis2/rest/services/dmr5g/ImageServer/exportImage"  # ČÚZK, CC BY 4.0
RUIAN = "https://vdp.cuzk.gov.cz/vymenny_format/soucasna/{datum}_OB_582786_UKSH.xml.zip"  # ČÚZK, CC BY 4.0
# OpenStreetMap (ODbL) – hotové výřezy, protože Overpass a Geofabrik odsud nefungují
OSM_BRNO = "https://download.bbbike.org/osm/bbbike/Brno/Brno.osm.pbf"
OSM_JMK = "https://download.openstreetmap.fr/extracts/europe/czech_republic/jihomoravsky-latest.osm.pbf"
