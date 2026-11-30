# explain() no MongoDB Atlas

Gerado em 2026-11-30T08:04:06-03:00 por `mongodb/pipelines.py --explicar` (verbosidade executionStats), com os índices de `mongodb/carga.py` e a fato do recorte (550.294 documentos). IXSCAN é leitura pelo índice; COLLSCAN é leitura da coleção inteira.

## C04. Cobertura mediana por porte do município e região em 2025

Coleção `agg_municipio_ano`. Estágios: FETCH. IXSCAN. PROJECTION_SIMPLE. Índices usados: _id_. ix_municipio_ano_ano. Documentos lidos: 5.572; chaves de índice lidas: 5.572; tempo no servidor: 679 ms.

<details><summary>explain completo</summary>

```json
{
 "explainVersion": "1",
 "stages": [
  {
   "$cursor": {
    "queryPlanner": {
     "namespace": "dw_bolsa_familia.agg_municipio_ano",
     "parsedQuery": {
      "$and": [
       {
        "ano": {
         "$eq": 2025
        }
       },
       {
        "familias_100mil_hab": {
         "$not": {
          "$eq": null
         }
        }
       }
      ]
     },
     "indexFilterSet": false,
     "queryHash": "B29E6CA8",
     "planCacheShapeHash": "B29E6CA8",
     "planCacheKey": "A431B960",
     "optimizationTimeMillis": 0,
     "maxIndexedOrSolutionsReached": false,
     "maxIndexedAndSolutionsReached": false,
     "maxScansToExplodeReached": false,
     "prunedSimilarIndexes": false,
     "winningPlan": {
      "isCached": false,
      "stage": "PROJECTION_SIMPLE",
      "transformBy": {
       "familias_100mil_hab": 1,
       "sk_municipio": 1,
       "_id": 0
      },
      "inputStage": {
       "stage": "FETCH",
       "filter": {
        "familias_100mil_hab": {
         "$not": {
          "$eq": null
         }
        }
       },
       "inputStage": {
        "stage": "IXSCAN",
        "keyPattern": {
         "ano": 1
        },
        "indexName": "ix_municipio_ano_ano",
        "isMultiKey": false,
        "multiKeyPaths": {
         "ano": []
        },
        "isUnique": false,
        "isSparse": false,
        "isPartial": false,
        "indexVersion": 2,
        "direction": "forward",
        "indexBounds": {
         "ano": [
          "[2025, 2025]"
         ]
        }
       }
      }
     },
     "rejectedPlans": []
    },
    "executionStats": {
     "executionSuccess": true,
     "nReturned": 5571,
     "executionTimeMillis": 679,
     "totalKeysExamined": 5571,
     "totalDocsExamined": 5571,
     "executionStages": {
      "isCached": false,
      "stage": "PROJECTION_SIMPLE",
      "nReturned": 5571,
      "executionTimeMillisEstimate": 13,
      "works": 5572,
      "advanced": 5571,
      "needTime": 0,
      "needYield": 0,
      "saveState": 13,
      "restoreState": 13,
      "isEOF": 1,
      "transformBy": {
       "familias_100mil_hab": 1,
       "sk_municipio": 1,
       "_id": 0
      },
      "inputStage": {
       "stage": "FETCH",
       "filter": {
        "familias_100mil_hab": {
         "$not": {
          "$eq": null
         }
        }
       },
       "nReturned": 5571,
       "executionTimeMillisEstimate": 11,
       "works": 5572,
       "advanced": 5571,
       "needTime": 0,
       "needYield": 0,
       "saveState": 13,
       "restoreState": 13,
       "isEOF": 1,
       "docsExamined": 5571,
       "alreadyHasObj": 0,
       "inputStage": {
        "stage": "IXSCAN",
        "nReturned": 5571,
        "executionTimeMillisEstimate": 2,
        "works": 5572,
        "advanced": 5571,
        "needTime": 0,
        "needYield": 0,
        "saveState": 13,
        "restoreState": 13,
        "isEOF": 1,
        "keyPattern": {
         "ano": 1
        },
        "indexName": "ix_municipio_ano_ano",
        "isMultiKey": false,
        "multiKeyPaths": {
         "ano": []
        },
        "isUnique": false,
        "isSparse": false,
        "isPartial": false,
        "indexVersion": 2,
        "direction": "forward",
        "indexBounds": {
         "ano": [
          "[2025, 2025]"
         ]
        },
        "keysExamined": 5571,
        "seeks": 1,
        "dupsTested": 0,
        "dupsDropped": 0
       }
      }
     }
    }
   },
   "nReturned": 5571,
   "executionTimeMillisEstimate": 13
  },
  {
   "$lookup": {
    "from": "dim_municipio",
    "as": "m",
    "localField": "sk_municipio",
    "foreignField": "_id",
    "let": {},
    "pipeline": [
     {
      "$match": {
       "porte": {
        "$not": {
         "$eq": null
        }
       }
      }
     }
    ],
    "unwinding": {
     "preserveNullAndEmptyArrays": false
    }
   },
   "totalDocsExamined": 5572,
   "totalKeysExamined": 5572,
   "collectionScans": 0,
   "indexesUsed": [
    "_id_"
   ],
   "nReturned": 5570,
   "executionTimeMillisEstimate": 669
  },
  {
   "$group": {
    "_id": {
     "regiao": "$m.regiao",
     "porte": "$m.porte"
    },
    "municipios": {
     "$sum": {
      "$const": 1
     }
    },
    "valores": {
     "$push": "$familias_100mil_hab"
    },
    "menor_populacao": {
     "$min": "$m.populacao_censo2022"
    }
   },
   "maxAccumulatorMemoryUsageBytes": {
    "municipios": 3200,
    "valores": 90920,
    "menor_populacao": 1800
   },
   "totalOutputDataSizeBytes": 104765,
   "usedDisk": false,
   "spills": 0,
   "spilledDataStorageSize": 0,
   "numBytesSpilledEstimate": 0,
   "spilledRecords": 0,
   "nReturned": 25,
   "executionTimeMillisEstimate": 678
  },
  {
   "$set": {
    "valores": {
     "$sortArray": {
      "input": "$valores",
      "sortBy": 1
     }
    }
   },
   "nReturned": 25,
   "executionTimeMillisEstimate": 678
  },
  {
   "$sort": {
    "sortKey": {
     "_id.regiao": 1,
     "menor_populacao": 1
    }
   },
   "totalDataSizeSortedBytesEstimate": 106765,
   "usedDisk": false,
   "spills": 0,
   "spilledDataStorageSize": 0,
   "nReturned": 25,
   "executionTimeMillisEstimate": 678
  },
  {
   "$project": {
    "municipios": true,
    "regiao": "$_id.regiao",
    "porte": "$_id.porte",
    "cobertura_p25": {
     "$round": [
      {
       "$let": {
        "vars": {
         "pos": {
          "$multiply": [
           {
            "$const": 0.25
           },
           {
            "$subtract": [
             {
              "$size": [
               "$valores"
              ]
             },
             {
              "$const": 1
             }
            ]
           }
          ]
         }
        },
        "in": {
         "$let": {
          "vars": {
           "lo": {
            "$floor": [
             "$$pos"
            ]
           },
           "hi": {
            "$ceil": [
             "$$pos"
            ]
           }
          },
          "in": {
           "$add": [
            {
             "$arrayElemAt": [
              "$valores",
              {
               "$convert": {
                "input": "$$lo",
                "to": {
                 "$const": "int"
                }
               }
              }
             ]
            },
            {
             "$multiply": [
              {
               "$subtract": [
                "$$pos",
                "$$lo"
               ]
              },
              {
               "$subtract": [
                {
                 "$arrayElemAt": [
                  "$valores",
                  {
                   "$convert": {
                    "input": "$$hi",
                    "to": {
                     "$const": "int"
                    }
                   }
                  }
                 ]
                },
                {
                 "$arrayElemAt": [
                  "$valores",
                  {
                   "$convert": {
                    "input": "$$lo",
                    "to": {
                     "$const": "int"
                    }
                   }
                  }
                 ]
                }
               ]
              }
             ]
            }
           ]
          }
         }
        }
       }
      },
      {
       "$const": 0
      }
     ]
    },
    "cobertura_mediana": {
     "$round": [
      {
       "$let": {
        "vars": {
         "pos": {
          "$multiply": [
           {
            "$const": 0.5
           },
           {
            "$subtract": [
             {
              "$size": [
               "$valores"
              ]
             },
             {
              "$const": 1
             }
            ]
           }
          ]
         }
        },
        "in": {
         "$let": {
          "vars": {
           "lo": {
            "$floor": [
             "$$pos"
            ]
           },
           "hi": {
            "$ceil": [
             "$$pos"
            ]
           }
          },
          "in": {
           "$add": [
            {
             "$arrayElemAt": [
              "$valores",
              {
               "$convert": {
                "input": "$$lo",
                "to": {
                 "$const": "int"
                }
               }
              }
             ]
            },
            {
             "$multiply": [
              {
               "$subtract": [
                "$$pos",
                "$$lo"
               ]
              },
              {
               "$subtract": [
                {
                 "$arrayElemAt": [
                  "$valores",
                  {
                   "$convert": {
                    "input": "$$hi",
                    "to": {
                     "$const": "int"
                    }
                   }
                  }
                 ]
                },
                {
                 "$arrayElemAt": [
                  "$valores",
                  {
                   "$convert": {
                    "input": "$$lo",
                    "to": {
                     "$const": "int"
                    }
                   }
                  }
                 ]
                }
               ]
              }
             ]
            }
           ]
          }
         }
        }
       }
      },
      {
       "$const": 0
      }
     ]
    },
    "cobertura_p75": {
     "$round": [
      {
       "$let": {
        "vars": {
         "pos": {
          "$multiply": [
           {
            "$const": 0.75
           },
           {
            "$subtract": [
             {
              "$size": [
               "$valores"
              ]
             },
             {
              "$const": 1
             }
            ]
           }
          ]
         }
        },
        "in": {
         "$let": {
          "vars": {
           "lo": {
            "$floor": [
             "$$pos"
            ]
           },
           "hi": {
            "$ceil": [
             "$$pos"
            ]
           }
          },
          "in": {
           "$add": [
            {
             "$arrayElemAt": [
              "$valores",
              {
               "$convert": {
                "input": "$$lo",
                "to": {
                 "$const": "int"
                }
               }
              }
             ]
            },
            {
             "$multiply": [
              {
               "$subtract": [
                "$$pos",
                "$$lo"
               ]
              },
              {
               "$subtract": [
                {
                 "$arrayElemAt": [
                  "$valores",
                  {
                   "$convert": {
                    "input": "$$hi",
                    "to": {
                     "$const": "int"
                    }
                   }
                  }
                 ]
                },
                {
                 "$arrayElemAt": [
                  "$valores",
                  {
                   "$convert": {
                    "input": "$$lo",
                    "to": {
                     "$const": "int"
                    }
                   }
                  }
                 ]
                }
               ]
              }
             ]
            }
           ]
          }
         }
        }
       }
      },
      {
       "$const": 0
      }
     ]
    },
    "_id": false
   },
   "nReturned": 25,
   "executionTimeMillisEstimate": 678
  }
 ],
 "queryShapeHash": "90F49010A8291DB176802B4CE687E7A20465AD50098450CB77D93681FCE99587",
 "serverInfo": {
  "host": "ac-0eaymsu-shard-00-02.qff1m7h.mongodb.net",
  "port": 27017,
  "version": "8.0.39-patch-a3d00565977",
  "gitVersion": "006f5e693ffeb7c76a8833334050a8ff648c2985"
 },
 "serverParameters": {
  "internalQueryFacetBufferSizeBytes": 104857600,
  "internalQueryFacetMaxOutputDocSizeBytes": 104857600,
  "internalLookupStageIntermediateDocumentMaxSizeBytes": 16793600,
  "internalDocumentSourceGroupMaxMemoryBytes": 104857600,
  "internalQueryMaxBlockingSortMemoryUsageBytes": 33554432,
  "internalQueryProhibitBlockingMergeOnMongoS": 0,
  "internalQueryMaxAddToSetBytes": 104857600,
  "internalDocumentSourceSetWindowFieldsMaxMemoryBytes": 104857600,
  "internalQueryFrameworkControl": "trySbeRestricted",
  "internalQueryPlannerIgnoreIndexWithCollationForRegex": 1
 },
 "command": {
  "aggregate": "agg_municipio_ano",
  "pipeline": [
   {
    "$match": {
     "ano": 2025,
     "familias_100mil_hab": {
      "$ne": null
     }
    }
   },
   {
    "$lookup": {
     "from": "dim_municipio",
     "localField": "sk_municipio",
     "foreignField": "_id",
     "as": "m"
    }
   },
   {
    "$unwind": "$m"
   },
   {
    "$match": {
     "m.porte": {
      "$ne": null
     }
    }
   },
   {
    "$group": {
     "_id": {
      "regiao": "$m.regiao",
      "porte": "$m.porte"
     },
     "municipios": {
      "$sum": 1
     },
     "valores": {
      "$push": "$familias_100mil_hab"
     },
     "menor_populacao": {
      "$min": "$m.populacao_censo2022"
     }
    }
   },
   {
    "$set": {
     "valores": {
      "$sortArray": {
       "input": "$valores",
       "sortBy": 1
      }
     }
    }
   },
   {
    "$sort": {
     "_id.regiao": 1,
     "menor_populacao": 1
    }
   },
   {
    "$project": {
     "_id": 0,
     "regiao": "$_id.regiao",
     "porte": "$_id.porte",
     "municipios": 1,
     "cobertura_p25": {
      "$round": [
       {
        "$let": {
         "vars": {
          "pos": {
           "$multiply": [
            0.25,
            {
             "$subtract": [
              {
               "$size": "$valores"
              },
              1
             ]
            }
           ]
          }
         },
         "in": {
          "$let": {
           "vars": {
            "lo": {
             "$floor": "$$pos"
            },
            "hi": {
             "$ceil": "$$pos"
            }
           },
           "in": {
            "$add": [
             {
              "$arrayElemAt": [
               "$valores",
               {
                "$toInt": "$$lo"
               }
              ]
             },
             {
              "$multiply": [
               {
                "$subtract": [
                 "$$pos",
                 "$$lo"
                ]
               },
               {
                "$subtract": [
                 {
                  "$arrayElemAt": [
                   "$valores",
                   {
                    "$toInt": "$$hi"
                   }
                  ]
                 },
                 {
                  "$arrayElemAt": [
                   "$valores",
                   {
                    "$toInt": "$$lo"
                   }
                  ]
                 }
                ]
               }
              ]
             }
            ]
           }
          }
         }
        }
       },
       0
      ]
     },
     "cobertura_mediana": {
      "$round": [
       {
        "$let": {
         "vars": {
          "pos": {
           "$multiply": [
            0.5,
            {
             "$subtract": [
              {
               "$size": "$valores"
              },
              1
             ]
            }
           ]
          }
         },
         "in": {
          "$let": {
           "vars": {
            "lo": {
             "$floor": "$$pos"
            },
            "hi": {
             "$ceil": "$$pos"
            }
           },
           "in": {
            "$add": [
             {
              "$arrayElemAt": [
               "$valores",
               {
                "$toInt": "$$lo"
               }
              ]
             },
             {
              "$multiply": [
               {
                "$subtract": [
                 "$$pos",
                 "$$lo"
                ]
               },
               {
                "$subtract": [
                 {
                  "$arrayElemAt": [
                   "$valores",
                   {
                    "$toInt": "$$hi"
                   }
                  ]
                 },
                 {
                  "$arrayElemAt": [
                   "$valores",
                   {
                    "$toInt": "$$lo"
                   }
                  ]
                 }
                ]
               }
              ]
             }
            ]
           }
          }
         }
        }
       },
       0
      ]
     },
     "cobertura_p75": {
      "$round": [
       {
        "$let": {
         "vars": {
          "pos": {
           "$multiply": [
            0.75,
            {
             "$subtract": [
              {
               "$size": "$valores"
              },
              1
             ]
            }
           ]
          }
         },
         "in": {
          "$let": {
           "vars": {
            "lo": {
             "$floor": "$$pos"
            },
            "hi": {
             "$ceil": "$$pos"
            }
           },
           "in": {
            "$add": [
             {
              "$arrayElemAt": [
               "$valores",
               {
                "$toInt": "$$lo"
               }
              ]
             },
             {
              "$multiply": [
               {
                "$subtract": [
                 "$$pos",
                 "$$lo"
                ]
               },
               {
                "$subtract": [
                 {
                  "$arrayElemAt": [
                   "$valores",
                   {
                    "$toInt": "$$hi"
                   }
                  ]
                 },
                 {
                  "$arrayElemAt": [
                   "$valores",
                   {
                    "$toInt": "$$lo"
                   }
                  ]
                 }
                ]
               }
              ]
             }
            ]
           }
          }
         }
        }
       },
       0
      ]
     }
    }
   }
  ],
  "cursor": {},
  "$db": "dw_bolsa_familia"
 },
 "ok": 1.0,
 "$clusterTime": {
  "clusterTime": "Timestamp(1796036643, 6)",
  "signature": {
   "hash": "b'\\x00Y\\xd1\\x1ak\\tI^yED\\x8dV\\x85\\x14F\\x95\\x85?\\xa8'",
   "keyId": 7660513178203193347
  }
 },
 "operationTime": "Timestamp(1796036643, 6)"
}
```

</details>

## C07. Perfil das famílias que saíram em jul/2025

Coleção `fato_pagamento`. Estágios: FETCH. GROUP. IXSCAN. PROJECTION_SIMPLE. coscan. filter. group. ixseek. limit. nlj. project. seek. unwind. Índices usados: ix_fato_ano_mes. ix_fato_familia. Documentos lidos: 59.715; chaves de índice lidas: 13.003; tempo no servidor: 1096 ms.

<details><summary>explain completo</summary>

```json
{
 "explainVersion": "2",
 "stages": [
  {
   "$cursor": {
    "queryPlanner": {
     "namespace": "dw_bolsa_familia.fato_pagamento",
     "parsedQuery": {
      "$and": [
       {
        "ano": {
         "$eq": 2025
        }
       },
       {
        "mes": {
         "$in": [
          6,
          7
         ]
        }
       },
       {
        "id_familia": {
         "$not": {
          "$eq": null
         }
        }
       }
      ]
     },
     "indexFilterSet": false,
     "queryHash": "4FE03B42",
     "planCacheShapeHash": "4FE03B42",
     "planCacheKey": "26D0FAEE",
     "optimizationTimeMillis": 1,
     "maxIndexedOrSolutionsReached": false,
     "maxIndexedAndSolutionsReached": false,
     "maxScansToExplodeReached": false,
     "prunedSimilarIndexes": false,
     "winningPlan": {
      "isCached": false,
      "queryPlan": {
       "stage": "GROUP",
       "planNodeId": 4,
       "inputStage": {
        "stage": "FETCH",
        "planNodeId": 2,
        "filter": {
         "id_familia": {
          "$not": {
           "$eq": null
          }
         }
        },
        "inputStage": {
         "stage": "IXSCAN",
         "planNodeId": 1,
         "keyPattern": {
          "ano": 1,
          "mes": 1
         },
         "indexName": "ix_fato_ano_mes",
         "isMultiKey": false,
         "multiKeyPaths": {
          "ano": [],
          "mes": []
         },
         "isUnique": false,
         "isSparse": false,
         "isPartial": false,
         "indexVersion": 2,
         "direction": "forward",
         "indexBounds": {
          "ano": [
           "[2025, 2025]"
          ],
          "mes": [
           "[6, 6]",
           "[7, 7]"
          ]
         }
        }
       }
      },
      "slotBasedPlan": {
       "slots": "$$RESULT=s26 env: { s4 = [{\"l\" : KS(2C0FD22B0C0104), \"h\" : KS(2C0FD22B0CFE04)}, {\"l\" : KS(2C0FD22B0E0104), \"h\" : KS(2C0FD22B0EFE04)}], s10 = {\"ano\" : 1, \"mes\" : 1} }",
       "stages": "[4] project [s26 = newObj(\"_id\", s19, \"valor_junho\", s23, \"em_junho\", s24, \"em_julho\", s25)] \n[4] project [s23 = doubleDoubleSumFinalize(s20), s24 = (s21 ?: null), s25 = (s22 ?: null)] \n[4] group [s19] [s20 = aggDoubleDoubleSum(\n    if (((s14 <=> 6) == 0) ?: (exists(s14) && typeMatch(s14, -65))) \n    then s15 \n    else 0 \n), s21 = max(fillType(\n    if (((s14 <=> 6) == 0) ?: (exists(s14) && typeMatch(s14, -65))) \n    then 1 \n    else 0 \n, 1088, Nothing)), s22 = max(fillType(\n    if (((s14 <=> 7) == 0) ?: (exists(s14) && typeMatch(s14, -65))) \n    then 1 \n    else 0 \n, 1088, Nothing))] spillSlots[s16, s17, s18] mergingExprs[aggMergeDoubleDoubleSums(s16), max(fillType(s17, 1088, Nothing)), max(fillType(s18, 1088, Nothing))] \n[4] project [s19 = (s13 ?: null)] \n[2] filter {!(traverseF(s13, lambda(l2.0) { ((\n    if (typeMatch(l2.0, 1024) ?: true) \n    then null \n    else move(l2.0) \n== null) ?: false) }, false))} \n[2] nlj inner [] [s1, s7, s8, s9, s10] \n    left \n        [1] nlj inner [] [s2, s3] \n            left \n                [1] project [s2 = getField(s5, \"l\"), s3 = getField(s5, \"h\")] \n                [1] unwind s5 s6 s4 false \n                [1] limit 1ll \n                [1] coscan \n            right \n                [1] ixseek s2 s3 s9 s1 s7 s8 [] @\"1ba0a416-3a54-47f6-8ff3-718354e601f3\" @\"ix_fato_ano_mes\" true \n    right \n        [2] limit 1ll \n        [2] seek s1 s11 s12 s7 s8 s9 s10 none none [s13 = id_familia, s14 = mes, s15 = valor] @\"1ba0a416-3a54-47f6-8ff3-718354e601f3\" true false \n"
      }
     },
     "rejectedPlans": [
      {
       "isCached": false,
       "stage": "PROJECTION_SIMPLE",
       "transformBy": {
        "id_familia": 1,
        "mes": 1,
        "valor": 1,
        "_id": 0
       },
       "inputStage": {
        "stage": "FETCH",
        "inputStage": {
         "stage": "IXSCAN",
         "keyPattern": {
          "id_familia": 1,
          "ano": 1,
          "mes": 1
         },
         "indexName": "ix_fato_familia",
         "isMultiKey": false,
         "multiKeyPaths": {
          "id_familia": [],
          "ano": [],
          "mes": []
         },
         "isUnique": false,
         "isSparse": false,
         "isPartial": false,
         "indexVersion": 2,
         "direction": "forward",
         "indexBounds": {
          "id_familia": [
           "[MinKey, null)",
           "(null, MaxKey]"
          ],
          "ano": [
           "[2025, 2025]"
          ],
          "mes": [
           "[6, 6]",
           "[7, 7]"
          ]
         }
        }
       }
      }
     ]
    },
    "executionStats": {
     "executionSuccess": true,
     "nReturned": 6758,
     "executionTimeMillis": 1096,
     "totalKeysExamined": 13003,
     "totalDocsExamined": 13003,
     "executionStages": {
      "stage": "project",
      "planNodeId": 4,
      "nReturned": 6758,
      "executionTimeMillisEstimate": 31,
      "opens": 1,
      "closes": 1,
      "saveState": 16,
      "restoreState": 16,
      "isEOF": 1,
      "projections": {
       "26": "newObj(\"_id\", s19, \"valor_junho\", s23, \"em_junho\", s24, \"em_julho\", s25) "
      },
      "inputStage": {
       "stage": "project",
       "planNodeId": 4,
       "nReturned": 6758,
       "executionTimeMillisEstimate": 31,
       "opens": 1,
       "closes": 1,
       "saveState": 16,
       "restoreState": 16,
       "isEOF": 1,
       "projections": {
        "23": "doubleDoubleSumFinalize(s20) ",
        "24": "(s21 ?: null) ",
        "25": "(s22 ?: null) "
       },
       "inputStage": {
        "stage": "group",
        "planNodeId": 4,
        "nReturned": 6758,
        "executionTimeMillisEstimate": 31,
        "opens": 1,
        "closes": 1,
        "saveState": 16,
        "restoreState": 16,
        "isEOF": 1,
        "groupBySlots": [
         19
        ],
        "expressions": {
         "20": "aggDoubleDoubleSum(\n    if (((s14 <=> 6) == 0) ?: (exists(s14) && typeMatch(s14, -65))) \n    then s15 \n    else 0 \n) ",
         "21": "max(fillType(\n    if (((s14 <=> 6) == 0) ?: (exists(s14) && typeMatch(s14, -65))) \n    then 1 \n    else 0 \n, 1088, Nothing)) ",
         "22": "max(fillType(\n    if (((s14 <=> 7) == 0) ?: (exists(s14) && typeMatch(s14, -65))) \n    then 1 \n    else 0 \n, 1088, Nothing)) ",
         "initExprs": {
          "20": null,
          "21": null,
          "22": null
         }
        },
        "mergingExprs": {
         "16": "aggMergeDoubleDoubleSums(s16) ",
         "17": "max(fillType(s17, 1088, Nothing)) ",
         "18": "max(fillType(s18, 1088, Nothing)) "
        },
        "usedDisk": false,
        "spills": 0,
        "spilledBytes": 0,
        "spilledRecords": 0,
        "spilledDataStorageSize": 0,
        "inputStage": {
         "stage": "project",
         "planNodeId": 4,
         "nReturned": 13003,
         "executionTimeMillisEstimate": 20,
         "opens": 1,
         "closes": 1,
         "saveState": 16,
         "restoreState": 16,
         "isEOF": 1,
         "projections": {
          "19": "(s13 ?: null) "
         },
         "inputStage": {
          "stage": "filter",
          "planNodeId": 2,
          "nReturned": 13003,
          "executionTimeMillisEstimate": 20,
          "opens": 1,
          "closes": 1,
          "saveState": 16,
          "restoreState": 16,
          "isEOF": 1,
          "numTested": 13003,
          "filter": "!(traverseF(s13, lambda(l2.0) { ((\n    if (typeMatch(l2.0, 1024) ?: true) \n    then null \n    else move(l2.0) \n== null) ?: false) }, false)) ",
          "inputStage": {
           "stage": "nlj",
           "planNodeId": 2,
           "nReturned": 13003,
           "executionTimeMillisEstimate": 14,
           "opens": 1,
           "closes": 1,
           "saveState": 16,
           "restoreState": 16,
           "isEOF": 1,
           "totalDocsExamined": 13003,
           "totalKeysExamined": 13003,
           "collectionScans": 0,
           "collectionSeeks": 13003,
           "indexScans": 0,
           "indexSeeks": 2,
           "indexesUsed": [
            "ix_fato_ano_mes"
           ],
           "innerOpens": 13003,
           "innerCloses": 1,
           "outerProjects": [],
           "outerCorrelated": [
            1,
            7,
            8,
            9,
            10
           ],
           "outerStage": {
            "stage": "nlj",
            "planNodeId": 1,
            "nReturned": 13003,
            "executionTimeMillisEstimate": 3,
            "opens": 1,
            "closes": 1,
            "saveState": 16,
            "restoreState": 16,
            "isEOF": 1,
            "totalDocsExamined": 0,
            "totalKeysExamined": 13003,
            "collectionScans": 0,
            "collectionSeeks": 0,
            "indexScans": 0,
            "indexSeeks": 2,
            "indexesUsed": [
             "ix_fato_ano_mes"
            ],
            "innerOpens": 2,
            "innerCloses": 1,
            "outerProjects": [],
            "outerCorrelated": [
             2,
             3
            ],
            "outerStage": {
             "stage": "project",
             "planNodeId": 1,
             "nReturned": 2,
             "executionTimeMillisEstimate": 0,
             "opens": 1,
             "closes": 1,
             "saveState": 16,
             "restoreState": 16,
             "isEOF": 1,
             "projections": {
              "2": "getField(s5, \"l\") ",
              "3": "getField(s5, \"h\") "
             },
             "inputStage": {
              "stage": "unwind",
              "planNodeId": 1,
              "nReturned": 2,
              "executionTimeMillisEstimate": 0,
              "opens": 1,
              "closes": 1,
              "saveState": 16,
              "restoreState": 16,
              "isEOF": 1,
              "inputSlot": 4,
              "outSlot": 5,
              "outIndexSlot": 6,
              "preserveNullAndEmptyArrays": 0,
              "inputStage": {
               "stage": "limit",
               "planNodeId": 1,
               "nReturned": 1,
               "executionTimeMillisEstimate": 0,
               "opens": 1,
               "closes": 1,
               "saveState": 16,
               "restoreState": 16,
               "isEOF": 1,
               "limit": 1,
               "inputStage": {
                "stage": "coscan",
                "planNodeId": 1,
                "nReturned": 1,
                "executionTimeMillisEstimate": 0,
                "opens": 1,
                "closes": 1,
                "saveState": 16,
                "restoreState": 16,
                "isEOF": 0
               }
              }
             }
            },
            "innerStage": {
             "stage": "ixseek",
             "planNodeId": 1,
             "nReturned": 13003,
             "executionTimeMillisEstimate": 3,
             "opens": 2,
             "closes": 1,
             "saveState": 16,
             "restoreState": 16,
             "isEOF": 1,
             "indexName": "ix_fato_ano_mes",
             "keysExamined": 13003,
             "seeks": 2,
             "numReads": 13005,
             "indexKeySlot": 9,
             "recordIdSlot": 1,
             "snapshotIdSlot": 7,
             "indexIdentSlot": 8,
             "outputSlots": [],
             "indexKeysToInclude": "00000000000000000000000000000000",
             "seekKeyLow": "s2 ",
             "seekKeyHigh": "s3 "
            }
           },
           "innerStage": {
            "stage": "limit",
            "planNodeId": 2,
            "nReturned": 13003,
            "executionTimeMillisEstimate": 6,
            "opens": 13003,
            "closes": 1,
            "saveState": 16,
            "restoreState": 16,
            "isEOF": 1,
            "limit": 1,
            "inputStage": {
             "stage": "seek",
             "planNodeId": 2,
             "nReturned": 13003,
             "executionTimeMillisEstimate": 6,
             "opens": 13003,
             "closes": 1,
             "saveState": 16,
             "restoreState": 16,
             "isEOF": 0,
             "numReads": 13003,
             "recordSlot": 11,
             "recordIdSlot": 12,
             "seekRecordIdSlot": 1,
             "snapshotIdSlot": 7,
             "indexIdentSlot": 8,
             "indexKeySlot": 9,
             "indexKeyPatternSlot": 10,
             "scanFieldNames": [
              "id_familia",
              "mes",
              "valor"
             ],
             "scanFieldSlots": [
              13,
              14,
              15
             ]
            }
           }
          }
         }
        }
       }
      }
     }
    }
   },
   "nReturned": 6758,
   "executionTimeMillisEstimate": 33
  },
  {
   "$match": {
    "em_junho": {
     "$eq": 1
    }
   },
   "nReturned": 6634,
   "executionTimeMillisEstimate": 33
  },
  {
   "$set": {
    "saiu": {
     "$subtract": [
      {
       "$const": 1
      },
      "$em_julho"
     ]
    }
   },
   "nReturned": 6634,
   "executionTimeMillisEstimate": 33
  },
  {
   "$lookup": {
    "from": "dim_faixa_valor",
    "as": "f",
    "let": {
     "v": "$valor_junho"
    },
    "pipeline": [
     {
      "$match": {
       "$expr": {
        "$and": [
         {
          "$or": [
           {
            "$eq": [
             "$valor_min",
             null
            ]
           },
           {
            "$gte": [
             "$$v",
             "$valor_min"
            ]
           }
          ]
         },
         {
          "$or": [
           {
            "$eq": [
             "$valor_max",
             null
            ]
           },
           {
            "$lt": [
             "$$v",
             "$valor_max"
            ]
           }
          ]
         }
        ]
       }
      }
     }
    ],
    "unwinding": {
     "preserveNullAndEmptyArrays": false
    }
   },
   "totalDocsExamined": 59715,
   "totalKeysExamined": 0,
   "collectionScans": 6635,
   "indexesUsed": [],
   "nReturned": 6634,
   "executionTimeMillisEstimate": 1095
  },
  {
   "$group": {
    "_id": {
     "sk": "$f._id",
     "faixa": "$f.faixa"
    },
    "familias_em_junho": {
     "$sum": {
      "$const": 1
     }
    },
    "sairam_em_julho": {
     "$sum": "$saiu"
    },
    "fracao_que_saiu": {
     "$avg": "$saiu"
    }
   },
   "maxAccumulatorMemoryUsageBytes": {
    "familias_em_junho": 768,
    "sairam_em_julho": 768,
    "fracao_que_saiu": 624
   },
   "totalOutputDataSizeBytes": 3947,
   "usedDisk": false,
   "spills": 0,
   "spilledDataStorageSize": 0,
   "numBytesSpilledEstimate": 0,
   "spilledRecords": 0,
   "nReturned": 6,
   "executionTimeMillisEstimate": 1095
  },
  {
   "$_internalSetWindowFields": {
    "output": {
     "total_saidas": {
      "$sum": "$sairam_em_julho",
      "window": {
       "documents": [
        "unbounded",
        "unbounded"
       ]
      }
     }
    }
   },
   "maxFunctionMemoryUsageBytes": {
    "total_saidas": 128
   },
   "maxTotalMemoryUsageBytes": 4075,
   "usedDisk": false,
   "nReturned": 6,
   "executionTimeMillisEstimate": 1095
  },
  {
   "$sort": {
    "sortKey": {
     "_id.sk": 1
    }
   },
   "totalDataSizeSortedBytesEstimate": 3995,
   "usedDisk": false,
   "spills": 0,
   "spilledDataStorageSize": 0,
   "nReturned": 6,
   "executionTimeMillisEstimate": 1095
  },
  {
   "$project": {
    "familias_em_junho": true,
    "sairam_em_julho": true,
    "sk_faixa_valor": "$_id.sk",
    "valor_em_junho": "$_id.faixa",
    "pct_da_faixa_que_saiu": {
     "$round": [
      {
       "$multiply": [
        {
         "$const": 100
        },
        "$fracao_que_saiu"
       ]
      },
      {
       "$const": 1
      }
     ]
    },
    "pct_das_saidas": {
     "$round": [
      {
       "$divide": [
        {
         "$multiply": [
          {
           "$const": 100
          },
          "$sairam_em_julho"
         ]
        },
        "$total_saidas"
       ]
      },
      {
       "$const": 1
      }
     ]
    },
    "_id": false
   },
   "nReturned": 6,
   "executionTimeMillisEstimate": 1095
  }
 ],
 "queryShapeHash": "B77B4AD3B4C5B957BE5BB0C3E7C0D1EF4EE02F2108CBE8D0F3B97EA1A0F68E37",
 "serverInfo": {
  "host": "ac-0eaymsu-shard-00-02.qff1m7h.mongodb.net",
  "port": 27017,
  "version": "8.0.39-patch-a3d00565977",
  "gitVersion": "006f5e693ffeb7c76a8833334050a8ff648c2985"
 },
 "serverParameters": {
  "internalQueryFacetBufferSizeBytes": 104857600,
  "internalQueryFacetMaxOutputDocSizeBytes": 104857600,
  "internalLookupStageIntermediateDocumentMaxSizeBytes": 16793600,
  "internalDocumentSourceGroupMaxMemoryBytes": 104857600,
  "internalQueryMaxBlockingSortMemoryUsageBytes": 33554432,
  "internalQueryProhibitBlockingMergeOnMongoS": 0,
  "internalQueryMaxAddToSetBytes": 104857600,
  "internalDocumentSourceSetWindowFieldsMaxMemoryBytes": 104857600,
  "internalQueryFrameworkControl": "trySbeRestricted",
  "internalQueryPlannerIgnoreIndexWithCollationForRegex": 1
 },
 "command": {
  "aggregate": "fato_pagamento",
  "pipeline": [
   {
    "$match": {
     "ano": 2025,
     "mes": {
      "$in": [
       6,
       7
      ]
     },
     "id_familia": {
      "$ne": null
     }
    }
   },
   {
    "$group": {
     "_id": "$id_familia",
     "valor_junho": {
      "$sum": {
       "$cond": [
        {
         "$eq": [
          "$mes",
          6
         ]
        },
        "$valor",
        0
       ]
      }
     },
     "em_junho": {
      "$max": {
       "$cond": [
        {
         "$eq": [
          "$mes",
          6
         ]
        },
        1,
        0
       ]
      }
     },
     "em_julho": {
      "$max": {
       "$cond": [
        {
         "$eq": [
          "$mes",
          7
         ]
        },
        1,
        0
       ]
      }
     }
    }
   },
   {
    "$match": {
     "em_junho": 1
    }
   },
   {
    "$set": {
     "saiu": {
      "$subtract": [
       1,
       "$em_julho"
      ]
     }
    }
   },
   {
    "$lookup": {
     "from": "dim_faixa_valor",
     "let": {
      "v": "$valor_junho"
     },
     "as": "f",
     "pipeline": [
      {
       "$match": {
        "$expr": {
         "$and": [
          {
           "$or": [
            {
             "$eq": [
              "$valor_min",
              null
             ]
            },
            {
             "$gte": [
              "$$v",
              "$valor_min"
             ]
            }
           ]
          },
          {
           "$or": [
            {
             "$eq": [
              "$valor_max",
              null
             ]
            },
            {
             "$lt": [
              "$$v",
              "$valor_max"
             ]
            }
           ]
          }
         ]
        }
       }
      }
     ]
    }
   },
   {
    "$unwind": "$f"
   },
   {
    "$group": {
     "_id": {
      "sk": "$f._id",
      "faixa": "$f.faixa"
     },
     "familias_em_junho": {
      "$sum": 1
     },
     "sairam_em_julho": {
      "$sum": "$saiu"
     },
     "fracao_que_saiu": {
      "$avg": "$saiu"
     }
    }
   },
   {
    "$setWindowFields": {
     "output": {
      "total_saidas": {
       "$sum": "$sairam_em_julho"
      }
     }
    }
   },
   {
    "$sort": {
     "_id.sk": 1
    }
   },
   {
    "$project": {
     "_id": 0,
     "sk_faixa_valor": "$_id.sk",
     "valor_em_junho": "$_id.faixa",
     "familias_em_junho": 1,
     "sairam_em_julho": 1,
     "pct_da_faixa_que_saiu": {
      "$round": [
       {
        "$multiply": [
         100,
         "$fracao_que_saiu"
        ]
       },
       1
      ]
     },
     "pct_das_saidas": {
      "$round": [
       {
        "$divide": [
         {
          "$multiply": [
           100,
           "$sairam_em_julho"
          ]
         },
         "$total_saidas"
        ]
       },
       1
      ]
     }
    }
   }
  ],
  "cursor": {},
  "$db": "dw_bolsa_
```

</details>

## C09. Auxílio Brasil: total na base do Portal × piso legal e totais oficiais, por mês

Coleção `agg_brasil_mes`. Estágios: COLLSCAN. PROJECTION_SIMPLE. Índices usados: _id_. ix_fato_ano_mes. Documentos lidos: 100.004; chaves de índice lidas: 100.004; tempo no servidor: 579 ms.

<details><summary>explain completo</summary>

```json
{
 "explainVersion": "1",
 "stages": [
  {
   "$cursor": {
    "queryPlanner": {
     "namespace": "dw_bolsa_familia.agg_brasil_mes",
     "parsedQuery": {
      "fase_vigente": {
       "$eq": "Auxílio Brasil"
      }
     },
     "indexFilterSet": false,
     "queryHash": "3ADF7F41",
     "planCacheShapeHash": "3ADF7F41",
     "planCacheKey": "DF41A935",
     "optimizationTimeMillis": 0,
     "maxIndexedOrSolutionsReached": false,
     "maxIndexedAndSolutionsReached": false,
     "maxScansToExplodeReached": false,
     "prunedSimilarIndexes": false,
     "winningPlan": {
      "isCached": false,
      "stage": "PROJECTION_SIMPLE",
      "transformBy": {
       "ano": 1,
       "familias_mes_corrente": 1,
       "mes": 1,
       "sk_tempo": 1,
       "valor_por_familia": 1,
       "valor_total": 1,
       "_id": 0
      },
      "inputStage": {
       "stage": "COLLSCAN",
       "filter": {
        "fase_vigente": {
         "$eq": "Auxílio Brasil"
        }
       },
       "direction": "forward"
      }
     },
     "rejectedPlans": []
    },
    "executionStats": {
     "executionSuccess": true,
     "nReturned": 16,
     "executionTimeMillis": 579,
     "totalKeysExamined": 0,
     "totalDocsExamined": 93,
     "executionStages": {
      "isCached": false,
      "stage": "PROJECTION_SIMPLE",
      "nReturned": 16,
      "executionTimeMillisEstimate": 0,
      "works": 94,
      "advanced": 16,
      "needTime": 77,
      "needYield": 0,
      "saveState": 1,
      "restoreState": 1,
      "isEOF": 1,
      "transformBy": {
       "ano": 1,
       "familias_mes_corrente": 1,
       "mes": 1,
       "sk_tempo": 1,
       "valor_por_familia": 1,
       "valor_total": 1,
       "_id": 0
      },
      "inputStage": {
       "stage": "COLLSCAN",
       "filter": {
        "fase_vigente": {
         "$eq": "Auxílio Brasil"
        }
       },
       "nReturned": 16,
       "executionTimeMillisEstimate": 0,
       "works": 94,
       "advanced": 16,
       "needTime": 77,
       "needYield": 0,
       "saveState": 1,
       "restoreState": 1,
       "isEOF": 1,
       "direction": "forward",
       "docsExamined": 93
      }
     }
    }
   },
   "nReturned": 16,
   "executionTimeMillisEstimate": 0
  },
  {
   "$lookup": {
    "from": "dim_tempo",
    "as": "t",
    "localField": "sk_tempo",
    "foreignField": "_id",
    "unwinding": {
     "preserveNullAndEmptyArrays": false
    }
   },
   "totalDocsExamined": 16,
   "totalKeysExamined": 16,
   "collectionScans": 0,
   "indexesUsed": [
    "_id_"
   ],
   "nReturned": 16,
   "executionTimeMillisEstimate": 35
  },
  {
   "$lookup": {
    "from": "fato_pagamento",
    "as": "a",
    "let": {
     "ano": "$ano",
     "mes": "$mes",
     "piso": "$t.piso_auxilio_brasil"
    },
    "pipeline": [
     {
      "$match": {
       "$expr": {
        "$and": [
         {
          "$eq": [
           "$ano",
           "$$ano"
          ]
         },
         {
          "$eq": [
           "$mes",
           "$$mes"
          ]
         }
        ]
       },
       "sk_programa": 2,
       "meses_atraso": 0,
       "id_familia": {
        "$ne": null
       }
      }
     },
     {
      "$group": {
       "_id": "$id_familia",
       "valor_corrente": {
        "$sum": "$valor"
       }
      }
     },
     {
      "$group": {
       "_id": null,
       "familias_na_fato": {
        "$sum": 1
       },
       "abaixo": {
        "$sum": {
         "$cond": [
          {
           "$lt": [
            "$valor_corrente",
            "$$piso"
           ]
          },
          1,
          0
         ]
        }
       }
      }
     }
    ]
   },
   "totalDocsExamined": 100004,
   "totalKeysExamined": 100004,
   "collectionScans": 0,
   "indexesUsed": [
    "ix_fato_ano_mes"
   ],
   "nReturned": 16,
   "executionTimeMillisEstimate": 577
  },
  {
   "$set": {
    "a": {
     "$first": [
      "$a"
     ]
    },
    "o": {
     "$first": [
      {
       "$filter": {
        "input": {
         "$const": [
          {
           "ano": 2021,
           "mes": 11,
           "valor_oficial": 3250000000.0,
           "familias_oficial": 14500000.0,
           "fonte": "Ministério da Cidadania (Correio Braziliense)"
          },
          {
           "ano": 2022,
           "mes": 1,
           "valor_oficial": 7100000000.0,
           "familias_oficial": 17500000.0,
           "fonte": "Ministério da Cidadania (Brasil 61)"
          },
          {
           "ano": 2022,
           "mes": 2,
           "valor_oficial": 7200000000.0,
           "familias_oficial": 18000000.0,
           "fonte": "Ministério da Cidadania (BP Money)"
          },
          {
           "ano": 2022,
           "mes": 8,
           "valor_oficial": 12100000000.0,
           "familias_oficial": 20200000.0,
           "fonte": "Ministério da Cidadania (Agência Brasil)"
          },
          {
           "ano": 2022,
           "mes": 9,
           "valor_oficial": 12400000000.0,
           "familias_oficial": 20600000.0,
           "fonte": "ABC do ABC"
          },
          {
           "ano": 2022,
           "mes": 12,
           "valor_oficial": 13000000000.0,
           "familias_oficial": 21600000.0,
           "fonte": "Ministério da Cidadania (Brasil 61)"
          },
          {
           "ano": 2023,
           "mes": 1,
           "valor_oficial": 13000000000.0,
           "familias_oficial": 21900000.0,
           "fonte": "MDS (Brasil de Fato)"
          }
         ]
        },
        "as": "this",
        "cond": {
         "$and": [
          {
           "$eq": [
            "$$this.ano",
            "$ano"
           ]
          },
          {
           "$eq": [
            "$$this.mes",
            "$mes"
           ]
          }
         ]
        }
       }
      }
     ]
    }
   },
   "nReturned": 16,
   "executionTimeMillisEstimate": 577
  },
  {
   "$sort": {
    "sortKey": {
     "ano": 1,
     "mes": 1
    }
   },
   "totalDataSizeSortedBytesEstimate": 21591,
   "usedDisk": false,
   "spills": 0,
   "spilledDataStorageSize": 0,
   "nReturned": 16,
   "executionTimeMillisEstimate": 577
  },
  {
   "$project": {
    "periodo": {
     "$add": [
      {
       "$multiply": [
        "$ano",
        {
         "$const": 100
        }
       ]
      },
      "$mes"
     ]
    },
    "piso": "$t.piso_auxilio_brasil",
    "familias": "$familias_mes_corrente",
    "valor_base_bi": {
     "$round": [
      {
       "$divide": [
        "$valor_total",
        {
         "$const": 1000000000.0
        }
       ]
      },
      {
       "$const": 3
      }
     ]
    },
    "valor_por_familia": {
     "$round": [
      "$valor_por_familia",
      {
       "$const": 2
      }
     ]
    },
    "familias_abaixo_do_piso": {
     "$cond": [
      {
       "$eq": [
        {
         "$ifNull": [
          "$t.piso_auxilio_brasil",
          {
           "$const": null
          }
         ]
        },
        {
         "$const": null
        }
       ]
      },
      {
       "$const": null
      },
      "$a.abaixo"
     ]
    },
    "pct_abaixo_do_piso": {
     "$cond": [
      {
       "$eq": [
        {
         "$ifNull": [
          "$t.piso_auxilio_brasil",
          {
           "$const": null
          }
         ]
        },
        {
         "$const": null
        }
       ]
      },
      {
       "$const": null
      },
      {
       "$round": [
        {
         "$divide": [
          {
           "$multiply": [
            {
             "$const": 100
            },
            "$a.abaixo"
           ]
          },
          "$a.familias_na_fato"
         ]
        },
        {
         "$const": 1
        }
       ]
      }
     ]
    },
    "valor_oficial_bi": {
     "$round": [
      {
       "$divide": [
        "$o.valor_oficial",
        {
         "$const": 1000000000.0
        }
       ]
      },
      {
       "$const": 1
      }
     ]
    },
    "familias_oficial": "$o.familias_oficial",
    "pct_fora_da_base": {
     "$round": [
      {
       "$divide": [
        {
         "$multiply": [
          {
           "$const": 100
          },
          {
           "$subtract": [
            "$o.valor_oficial",
            "$valor_total"
           ]
          }
         ]
        },
        "$o.valor_oficial"
       ]
      },
      {
       "$const": 1
      }
     ]
    },
    "fonte": "$o.fonte",
    "_id": false
   },
   "nReturned": 16,
   "executionTimeMillisEstimate": 577
  }
 ],
 "queryShapeHash": "72CA90FD1FEADA65D57D71A1C00F06B6AEF74FC7D15E64197CE62F65ACDB5319",
 "serverInfo": {
  "host": "ac-0eaymsu-shard-00-02.qff1m7h.mongodb.net",
  "port": 27017,
  "version": "8.0.39-patch-a3d00565977",
  "gitVersion": "006f5e693ffeb7c76a8833334050a8ff648c2985"
 },
 "serverParameters": {
  "internalQueryFacetBufferSizeBytes": 104857600,
  "internalQueryFacetMaxOutputDocSizeBytes": 104857600,
  "internalLookupStageIntermediateDocumentMaxSizeBytes": 16793600,
  "internalDocumentSourceGroupMaxMemoryBytes": 104857600,
  "internalQueryMaxBlockingSortMemoryUsageBytes": 33554432,
  "internalQueryProhibitBlockingMergeOnMongoS": 0,
  "internalQueryMaxAddToSetBytes": 104857600,
  "internalDocumentSourceSetWindowFieldsMaxMemoryBytes": 104857600,
  "internalQueryFrameworkControl": "trySbeRestricted",
  "internalQueryPlannerIgnoreIndexWithCollationForRegex": 1
 },
 "command": {
  "aggregate": "agg_brasil_mes",
  "pipeline": [
   {
    "$match": {
     "fase_vigente": "Auxílio Brasil"
    }
   },
   {
    "$lookup": {
     "from": "dim_tempo",
     "localField": "sk_tempo",
     "foreignField": "_id",
     "as": "t"
    }
   },
   {
    "$unwind": "$t"
   },
   {
    "$lookup": {
     "from": "fato_pagamento",
     "let": {
      "ano": "$ano",
      "mes": "$mes",
      "piso": "$t.piso_auxilio_brasil"
     },
     "as": "a",
     "pipeline": [
      {
       "$match": {
        "$expr": {
         "$and": [
          {
           "$eq": [
            "$ano",
            "$$ano"
           ]
          },
          {
           "$eq": [
            "$mes",
            "$$mes"
           ]
          }
         ]
        },
        "sk_programa": 2,
        "meses_atraso": 0,
        "id_familia": {
         "$ne": null
        }
       }
      },
      {
       "$group": {
        "_id": "$id_familia",
        "valor_corrente": {
         "$sum": "$valor"
        }
       }
      },
      {
       "$group": {
        "_id": null,
        "familias_na_fato": {
         "$sum": 1
        },
        "abaixo": {
         "$sum": {
          "$cond": [
           {
            "$lt": [
             "$valor_corrente",
             "$$piso"
            ]
           },
           1,
           0
          ]
         }
        }
       }
      }
     ]
    }
   },
   {
    "$set": {
     "a": {
      "$first": "$a"
     },
     "o": {
      "$first": {
       "$filter": {
        "input": {
         "$literal": [
          {
           "ano": 2021,
           "mes": 11,
           "valor_oficial": 3250000000.0,
           "familias_oficial": 14500000.0,
           "fonte": "Ministério da Cidadania (Correio Braziliense)"
          },
          {
           "ano": 2022,
           "mes": 1,
           "valor_oficial": 7100000000.0,
           "familias_oficial": 17500000.0,
           "fonte": "Ministério da Cidadania (Brasil 61)"
          },
          {
           "ano": 2022,
           "mes": 2,
           "valor_oficial": 7200000000.0,
           "familias_oficial": 18000000.0,
           "fonte": "Ministério da Cidadania (BP Money)"
          },
          {
           "ano": 2022,
           "mes": 8,
           "valor_oficial": 12100000000.0,
           "familias_oficial": 20200000.0,
           "fonte": "Ministério da Cidadania (Agência Brasil)"
          },
          {
           "ano": 2022,
           "mes": 9,
           "valor_oficial": 12400000000.0,
           "familias_oficial": 20600000.0,
           "fonte": "ABC do ABC"
          },
          {
           "ano": 2022,
           "mes": 12,
           "valor_oficial": 13000000000.0,
           "familias_oficial": 21600000.0,
           "fonte": "Ministério da Cidadania (Brasil 61)"
          },
          {
           "ano": 2023,
           "mes": 1,
           "valor_oficial": 13000000000.0,
           "familias_oficial": 21900000.0,
           "fonte": "MDS (Brasil de Fato)"
          }
         ]
        },
        "cond": {
         "$and": [
          {
           "$eq": [
            "$$this.ano",
            "$ano"
           ]
          },
          {
           "$eq": [
            "$$this.mes",
            "$mes"
           ]
          }
         ]
        }
       }
      }
     }
    }
   },
   {
    "$sort": {
     "ano": 1,
     "mes": 1
    }
   },
   {
    "$project": {
     "_id": 0,
     "periodo": {
      "$add": [
       {
        "$multiply": [
         "$ano",
         100
        ]
       },
       "$mes"
      ]
     },
     "piso": "$t.piso_auxilio_brasil",
     "familias": "$familias_mes_corrente",
     "valor_base_bi": {
      "$round": [
       {
        "$divide": [
         "$valor_total",
         1000000000.0
        ]
       },
       3
      ]
     },
     "valor_por_familia": {
      "$round": [
       "$valor_por_familia",
       2
      ]
     },
     "familias_abaixo_do_piso": {
      "$cond": [
       {
        "$eq": [
         {
          "$ifNull": [
           "$t.piso_auxilio_brasil",
           null
          ]
         },
         null
        ]
       },
       null,
       "$a.abaixo"
      ]
     },
     "pct_abaixo_do_piso": {
      "$cond": [
       {
        "$eq": [
         {
          "$ifNull": [
           "$t.piso_auxilio_brasil",
           null
          ]
         },
         null
        ]
       },
       null,
       {
        "$round": [
         {
          "$divide": [
           {
            "$multiply": [
             100,
             "$a.abaixo"
            ]
           },
           "$a.familias_na_fato"
          ]
         },
         1
        ]
       }
      ]
     },
     "valor_oficial_bi": {
      "$round": [
       {
        "$divide": [
         "$o.valor_oficial",
         1000000000.0
        ]
       },
       1
      ]
     },
     "familias_oficial": "$o.familias_oficial",
     "pct_fora_da_base": {
      "$round": [
       {
        "$divide": [
         {
          "$multiply": [
           100,
           {
            "$subtract": [
             "$o.valor_oficial",
             "$valor_total"
            ]
           }
          ]
         },
         "$o.valor_oficial"
        ]
       },
       1
      ]
     },
     "fonte": "$o.fonte"
    }
   }
  ],
  "cursor": {},
  "$db": "dw_bolsa_familia"
 },
 "ok": 1.0,
 "$clusterTime": {
  "clusterTime": "Timestamp(1796036645, 1)",
  "signature": {
   "hash": "b'\\xcfM-\\xe2\\xb9E\\xeb \\xcc\\xc5\\xa5\\xf6\\x9b`\\xec\\\\\\xc9\\xba\\x00K'",
   "keyId": 7660513178203193347
  }
 },
 "operationTime": "Timestamp(1796036645, 1)"
}
```

</details>

## C10. Peso dos pagamentos retroativos e dos valores extremos por fase e UF

Coleção `fato_pagamento`. Estágios: COLLSCAN. GROUP. group. project. scan. Índices usados: _id_. Documentos lidos: 550.294; chaves de índice lidas: 308; tempo no servidor: 523 ms.

<details><summary>explain completo</summary>

```json
{
 "explainVersion": "2",
 "stages": [
  {
   "$cursor": {
    "queryPlanner": {
     "namespace": "dw_bolsa_familia.fato_pagamento",
     "parsedQuery": {},
     "indexFilterSet": false,
     "queryHash": "665CF8C4",
     "planCacheShapeHash": "665CF8C4",
     "planCacheKey": "5CBECECC",
     "optimizationTimeMillis": 0,
     "maxIndexedOrSolutionsReached": false,
     "maxIndexedAndSolutionsReached": false,
     "maxScansToExplodeReached": false,
     "prunedSimilarIndexes": false,
     "winningPlan": {
      "isCached": false,
      "queryPlan": {
       "stage": "GROUP",
       "planNodeId": 3,
       "inputStage": {
        "stage": "COLLSCAN",
        "planNodeId": 1,
        "filter": {},
        "direction": "forward"
       }
      },
      "slotBasedPlan": {
       "slots": "$$RESULT=s14 env: {  }",
       "stages": "[3] project [s14 = newObj(\"_id\", s11, \"parcelas\", s12, \"valor\", s13)] \n[3] project [s11 = newObj(\"sk_programa\", s1, \"uf\", s3, \"sk_situacao\", s2), s12 = (convert ( s9, int32) ?: s9), s13 = doubleDoubleSumFinalize(s10)] \n[3] group [s1, s3, s2] [s9 = count(), s10 = aggDoubleDoubleSum(s4)] spillSlots[s7, s8] mergingExprs[sum(s7), aggMergeDoubleDoubleSums(s8)] \n[1] scan s5 s6 none none none none none none lowPriority [s1 = sk_programa, s2 = sk_situacao, s3 = uf, s4 = valor] @\"1ba0a416-3a54-47f6-8ff3-718354e601f3\" true false "
      }
     },
     "rejectedPlans": []
    },
    "executionStats": {
     "executionSuccess": true,
     "nReturned": 307,
     "executionTimeMillis": 523,
     "totalKeysExamined": 0,
     "totalDocsExamined": 550294,
     "executionStages": {
      "stage": "project",
      "planNodeId": 3,
      "nReturned": 307,
      "executionTimeMillisEstimate": 502,
      "opens": 1,
      "closes": 1,
      "saveState": 33,
      "restoreState": 33,
      "isEOF": 1,
      "projections": {
       "14": "newObj(\"_id\", s11, \"parcelas\", s12, \"valor\", s13) "
      },
      "inputStage": {
       "stage": "project",
       "planNodeId": 3,
       "nReturned": 307,
       "executionTimeMillisEstimate": 502,
       "opens": 1,
       "closes": 1,
       "saveState": 33,
       "restoreState": 33,
       "isEOF": 1,
       "projections": {
        "11": "newObj(\"sk_programa\", s1, \"uf\", s3, \"sk_situacao\", s2) ",
        "12": "(convert ( s9, int32) ?: s9) ",
        "13": "doubleDoubleSumFinalize(s10) "
       },
       "inputStage": {
        "stage": "group",
        "planNodeId": 3,
        "nReturned": 307,
        "executionTimeMillisEstimate": 502,
        "opens": 1,
        "closes": 1,
        "saveState": 33,
        "restoreState": 33,
        "isEOF": 1,
        "groupBySlots": [
         1,
         3,
         2
        ],
        "expressions": {
         "9": "count() ",
         "10": "aggDoubleDoubleSum(s4) ",
         "initExprs": {
          "9": null,
          "10": null
         }
        },
        "mergingExprs": {
         "7": "sum(s7) ",
         "8": "aggMergeDoubleDoubleSums(s8) "
        },
        "usedDisk": false,
        "spills": 0,
        "spilledBytes": 0,
        "spilledRecords": 0,
        "spilledDataStorageSize": 0,
        "inputStage": {
         "stage": "scan",
         "planNodeId": 1,
         "nReturned": 550294,
         "executionTimeMillisEstimate": 316,
         "opens": 1,
         "closes": 1,
         "saveState": 33,
         "restoreState": 33,
         "isEOF": 1,
         "numReads": 550294,
         "recordSlot": 5,
         "recordIdSlot": 6,
         "scanFieldNames": [
          "sk_programa",
          "sk_situacao",
          "uf",
          "valor"
         ],
         "scanFieldSlots": [
          1,
          2,
          3,
          4
         ]
        }
       }
      }
     }
    }
   },
   "nReturned": 307,
   "executionTimeMillisEstimate": 502
  },
  {
   "$lookup": {
    "from": "dim_situacao",
    "as": "s",
    "localField": "_id.sk_situacao",
    "foreignField": "_id",
    "unwinding": {
     "preserveNullAndEmptyArrays": false
    }
   },
   "totalDocsExamined": 308,
   "totalKeysExamined": 308,
   "collectionScans": 0,
   "indexesUsed": [
    "_id_"
   ],
   "nReturned": 307,
   "executionTimeMillisEstimate": 518
  },
  {
   "$group": {
    "_id": {
     "sk_programa": "$_id.sk_programa",
     "uf": "$_id.uf"
    },
    "parcelas": {
     "$sum": "$parcelas"
    },
    "valor": {
     "$sum": "$valor"
    },
    "parcelas_retro": {
     "$sum": {
      "$cond": [
       "$s.retroativo",
       "$parcelas",
       {
        "$const": 0
       }
      ]
     }
    },
    "valor_retro": {
     "$sum": {
      "$cond": [
       "$s.retroativo",
       "$valor",
       {
        "$const": 0
       }
      ]
     }
    },
    "parcelas_extremo": {
     "$sum": {
      "$cond": [
       "$s.valor_extremo",
       "$parcelas",
       {
        "$const": 0
       }
      ]
     }
    },
    "valor_extremo": {
     "$sum": {
      "$cond": [
       "$s.valor_extremo",
       "$valor",
       {
        "$const": 0
       }
      ]
     }
    }
   },
   "maxAccumulatorMemoryUsageBytes": {
    "parcelas": 10368,
    "valor": 10368,
    "parcelas_retro": 10368,
    "valor_retro": 10368,
    "parcelas_extremo": 10368,
    "valor_extremo": 10368
   },
   "totalOutputDataSizeBytes": 75690,
   "usedDisk": false,
   "spills": 0,
   "spilledDataStorageSize": 0,
   "numBytesSpilledEstimate": 0,
   "spilledRecords": 0,
   "nReturned": 81,
   "executionTimeMillisEstimate": 518
  },
  {
   "$lookup": {
    "from": "dim_programa",
    "as": "p",
    "localField": "_id.sk_programa",
    "foreignField": "_id",
    "unwinding": {
     "preserveNullAndEmptyArrays": false
    }
   },
   "totalDocsExamined": 81,
   "totalKeysExamined": 81,
   "collectionScans": 0,
   "indexesUsed": [
    "_id_"
   ],
   "nReturned": 81,
   "executionTimeMillisEstimate": 522
  },
  {
   "$sort": {
    "sortKey": {
     "_id.sk_programa": 1,
     "_id.uf": 1
    }
   },
   "totalDataSizeSortedBytesEstimate": 109116,
   "usedDisk": false,
   "spills": 0,
   "spilledDataStorageSize": 0,
   "nReturned": 81,
   "executionTimeMillisEstimate": 522
  },
  {
   "$project": {
    "parcelas": true,
    "fase": "$p.programa",
    "uf": "$_id.uf",
    "valor_total_mi": {
     "$round": [
      {
       "$divide": [
        "$valor",
        {
         "$const": 1000000.0
        }
       ]
      },
      {
       "$const": 1
      }
     ]
    },
    "pct_parcelas_retroativas": {
     "$round": [
      {
       "$divide": [
        {
         "$multiply": [
          {
           "$const": 100
          },
          "$parcelas_retro"
         ]
        },
        "$parcelas"
       ]
      },
      {
       "$const": 2
      }
     ]
    },
    "pct_valor_retroativo": {
     "$round": [
      {
       "$divide": [
        {
         "$multiply": [
          {
           "$const": 100
          },
          "$valor_retro"
         ]
        },
        "$valor"
       ]
      },
      {
       "$const": 2
      }
     ]
    },
    "pct_parcelas_valor_extremo": {
     "$round": [
      {
       "$divide": [
        {
         "$multiply": [
          {
           "$const": 100
          },
          "$parcelas_extremo"
         ]
        },
        "$parcelas"
       ]
      },
      {
       "$const": 3
      }
     ]
    },
    "pct_valor_extremo": {
     "$round": [
      {
       "$divide": [
        {
         "$multiply": [
          {
           "$const": 100
          },
          "$valor_extremo"
         ]
        },
        "$valor"
       ]
      },
      {
       "$const": 3
      }
     ]
    },
    "_id": false
   },
   "nReturned": 81,
   "executionTimeMillisEstimate": 522
  }
 ],
 "queryShapeHash": "0D08EBB44FA9DB3C079194F2AFB7FCB9E4DC956E9E2D2BAE3E6F8BE988EA53D6",
 "serverInfo": {
  "host": "ac-0eaymsu-shard-00-02.qff1m7h.mongodb.net",
  "port": 27017,
  "version": "8.0.39-patch-a3d00565977",
  "gitVersion": "006f5e693ffeb7c76a8833334050a8ff648c2985"
 },
 "serverParameters": {
  "internalQueryFacetBufferSizeBytes": 104857600,
  "internalQueryFacetMaxOutputDocSizeBytes": 104857600,
  "internalLookupStageIntermediateDocumentMaxSizeBytes": 16793600,
  "internalDocumentSourceGroupMaxMemoryBytes": 104857600,
  "internalQueryMaxBlockingSortMemoryUsageBytes": 33554432,
  "internalQueryProhibitBlockingMergeOnMongoS": 0,
  "internalQueryMaxAddToSetBytes": 104857600,
  "internalDocumentSourceSetWindowFieldsMaxMemoryBytes": 104857600,
  "internalQueryFrameworkControl": "trySbeRestricted",
  "internalQueryPlannerIgnoreIndexWithCollationForRegex": 1
 },
 "command": {
  "aggregate": "fato_pagamento",
  "pipeline": [
   {
    "$group": {
     "_id": {
      "sk_programa": "$sk_programa",
      "uf": "$uf",
      "sk_situacao": "$sk_situacao"
     },
     "parcelas": {
      "$sum": 1
     },
     "valor": {
      "$sum": "$valor"
     }
    }
   },
   {
    "$lookup": {
     "from": "dim_situacao",
     "localField": "_id.sk_situacao",
     "foreignField": "_id",
     "as": "s"
    }
   },
   {
    "$unwind": "$s"
   },
   {
    "$group": {
     "_id": {
      "sk_programa": "$_id.sk_programa",
      "uf": "$_id.uf"
     },
     "parcelas": {
      "$sum": "$parcelas"
     },
     "valor": {
      "$sum": "$valor"
     },
     "parcelas_retro": {
      "$sum": {
       "$cond": [
        "$s.retroativo",
        "$parcelas",
        0
       ]
      }
     },
     "valor_retro": {
      "$sum": {
       "$cond": [
        "$s.retroativo",
        "$valor",
        0
       ]
      }
     },
     "parcelas_extremo": {
      "$sum": {
       "$cond": [
        "$s.valor_extremo",
        "$parcelas",
        0
       ]
      }
     },
     "valor_extremo": {
      "$sum": {
       "$cond": [
        "$s.valor_extremo",
        "$valor",
        0
       ]
      }
     }
    }
   },
   {
    "$lookup": {
     "from": "dim_programa",
     "localField": "_id.sk_programa",
     "foreignField": "_id",
     "as": "p"
    }
   },
   {
    "$unwind": "$p"
   },
   {
    "$sort": {
     "_id.sk_programa": 1,
     "_id.uf": 1
    }
   },
   {
    "$project": {
     "_id": 0,
     "fase": "$p.programa",
     "uf": "$_id.uf",
     "parcelas": 1,
     "valor_total_mi": {
      "$round": [
       {
        "$divide": [
         "$valor",
         1000000.0
        ]
       },
       1
      ]
     },
     "pct_parcelas_retroativas": {
      "$round": [
       {
        "$divide": [
         {
          "$multiply": [
           100,
           "$parcelas_retro"
          ]
         },
         "$parcelas"
        ]
       },
       2
      ]
     },
     "pct_valor_retroativo": {
      "$round": [
       {
        "$divide": [
         {
          "$multiply": [
           100,
           "$valor_retro"
          ]
         },
         "$valor"
        ]
       },
       2
      ]
     },
     "pct_parcelas_valor_extremo": {
      "$round": [
       {
        "$divide": [
         {
          "$multiply": [
           100,
           "$parcelas_extremo"
          ]
         },
         "$parcelas"
        ]
       },
       3
      ]
     },
     "pct_valor_extremo": {
      "$round": [
       {
        "$divide": [
         {
          "$multiply": [
           100,
           "$valor_extremo"
          ]
         },
         "$valor"
        ]
       },
       3
      ]
     }
    }
   }
  ],
  "cursor": {},
  "$db": "dw_bolsa_familia"
 },
 "ok": 1.0,
 "$clusterTime": {
  "clusterTime": "Timestamp(1796036645, 1)",
  "signature": {
   "hash": "b'\\xcfM-\\xe2\\xb9E\\xeb \\xcc\\xc5\\xa5\\xf6\\x9b`\\xec\\\\\\xc9\\xba\\x00K'",
   "keyId": 7660513178203193347
  }
 },
 "operationTime": "Timestamp(1796036645, 1)"
}
```

</details>

