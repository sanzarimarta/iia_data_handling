import datetime

def metadati_dict():
    """
        Ritorna:
          - metadati misurazioni
          -
    """
    metadati = {"metadati_misurazioni": [
            {
                "codice": "CO2",
                "nome": "CO2",
                "unit": "ppm",
                "measure_label": "CO2",
                "tipo": "Electroacoustic",
                "range": "400-5,000 ppm",
                "resolution": "1.0",
                "accuracy": "10%"
            },
            {
                "codice": "TCO2",
                "nome": "TCO2",
                "unit": "°C",
                "measure_label": "TCO2",
                "tipo": "Solid state",
                "range": "-10 – 60",
                "resolution": "1",
                "accuracy": "1%",
                "note": "temperatura dell'aria"
            },
            {
                "codice": "RHCO2",
                "nome": "RHCO2",
                "unit": "%",
                "measure_label": "RHCO2",
                "tipo": "Solid state",
                "range": "0 – 95",
                "resolution": "1.0",
                "accuracy": "6%",
                "note": "umidità dell'aria"
            },
            {
                "codice": "PM1",
                "nome": "PM1",
                "unit": "µg/m³",
                "measure_label": "PM1",
                "tipo": "Optical particle counter",
                "range": "0-1000 µg/m³",
                "resolution": "1.0",
                "accuracy": ""
            },
            {
                "codice": "PM10",
                "nome": "PM10",
                "unit": "µg/m³",
                "measure_label": "PM10",
                "tipo": "Optical particle counter",
                "range": "0-1000 µg/m³",
                "resolution": "1.0",
                "accuracy": ""
            },
            {
                "codice": "VOCi",
                "nome": "composti organici volatili",
                "unit": "index",
                "measure_label": "VOCi",
                "tipo": "Solid state",
                "range": "0-500",
                "resolution": "",
                "accuracy": "10%"
            },
            {
                "codice": "NOXi",
                "nome": "NOXi",
                "unit": "index",
                "measure_label": "NOXi",
                "tipo": "Solid state",
                "range": "0-500",
                "resolution": "",
                "accuracy": "10%"
            },
            {
                "codice": "Altitude",
                "nome": "Altitude",
                "unit": "m",
                "measure_label": "Altitude",
                "tipo": "",
                "range": "0-inf m",
                "resolution": "",
                "accuracy": "",
                "note": "altitudine rilevata"
            }
            ]
            }
    #CO2, TCO2, RHCO2, PM1, PM10, VOCi, NOXi
    charts = {"configRaw": {
        "charts": [
            {
                "prop": [
                    {
                        "agg": "avg",
                        "col": "CO2"
                    },
                    {
                        "agg": "avg",
                        "col": "PM1"
                    },
                    {
                        "agg": "avg",
                        "col": "PM10"
                    },
                    {
                        "agg": "avg",
                        "col": "VOCi"
                    },
                    {
                        "agg": "avg",
                        "col": "NOXi"
                    },
                    {
                        "agg": "avg",
                        "col": "Altitude"
                    }
                ],
                "type": "line",
                "chart_name": "Andamento medio degli inquinanti"
            },
            {
                "prop": [
                    {
                        "agg": "avg",
                        "col": "CO2"
                    },
                    {
                        "agg": "avg",
                        "col": "PM1"
                    },
                    {
                        "agg": "avg",
                        "col": "PM10"
                    },
                    {
                        "agg": "avg",
                        "col": "VOCi"
                    },
                    {
                        "agg": "avg",
                        "col": "NOXi"
                    },
                    {
                        "agg": "avg",
                        "col": "Altitude"
                    }
                ],
                "type": "bar",
                "chart_name": "Valori medi degli inquinanti"
            },
            {
                "prop": [
                    {
                        "agg": "sum",
                        "col": "CO2"
                    },
                    {
                        "agg": "sum",
                        "col": "PM1"
                    },
                    {
                        "agg": "sum",
                        "col": "PM10"
                    },
                    {
                        "agg": "sum",
                        "col": "VOCi"
                    },
                    {
                        "agg": "sum",
                        "col": "NOXi"
                    },
                    {
                        "agg": "sum",
                        "col": "Altitude"
                    }
                ],
                "type": "bar",
                "chart_name": "Valori cumulati degli inquinanti"
            },
            {
                "prop": [
                    {
                        "agg": "avg",
                        "col": "PM1"
                    },
                    {
                        "agg": "avg",
                        "col": "PM10"
                    }
                ],
                "type": "line",
                "chart_name": "Andamento medio del particolato"
            },
            {
                "prop": [
                    {
                        "agg": "avg",
                        "col": "PM1"
                    },
                    {
                        "agg": "avg",
                        "col": "PM10"
                    }
                ],
                "type": "pie",
                "chart_name": "Distribuzione media del particolato"
            },
            {
                "prop": [
                    {
                        "agg": "avg",
                        "col": "TCO2"
                    },
                    {
                        "agg": "avg",
                        "col": "RHCO2"
                    }
                ],
                "type": "line",
                "chart_name": "Andamento medio dei parametri meteo"
            },
            {
                "prop": [
                    {
                        "agg": "avg",
                        "col": "TCO2"
                    },
                    {
                        "agg": "avg",
                        "col": "RHCO2"
                    }
                ],
                "type": "bar",
                "chart_name": "Valori medi dei parametri meteo"
            }
        ],
        "table_data": [
            "avg_CO2",
            "avg_PM1",
            "avg_PM10",
            "avg_VOCi",
            "avg_NOXi",
            "avg_TCO2",
            "avg_RHCO2",
            "avg_Altitude",
            "sum_CO2",
            "sum_PM1",
            "sum_PM10",
            "sum_VOCi",
            "sum_NOXi",
            "sum_TCO2",
            "sum_RHCO2",
            "sum_Altitude"
        ]
        }
    }

    features = []
    for index in range(1,9):
        if index == 2 or index == 4:
            continue
        properties = {"general": {
            "codice": index,
            "nome": 'E' + str(index),
            "data_attivazione": datetime.datetime(2026, 6, 16, 16, 53, 44).isoformat(),
            "data_disattivazione": None,
            "frequenza": 120,
            "is_mobile": True
        },
            "information": {
                            "note": None
                            }
        }
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [15.084317, 37.5285321]
            },
            "properties": properties
        }
        features.append(feature)
    return {"type": "FeatureCollection", "metadati_misurazioni": metadati["metadati_misurazioni"], "features": features, "configRaw": charts["configRaw"]}