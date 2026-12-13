# Modelling and Integrating Polarity, Subjectivity and Emotion of Sentiment Data in a Data Warehouse

Dissertação de Mestrado em Engenharia de Software, Escola de Engenharia, Universidade do Minho (outubro de 2026)

**Autor:** Afonso Miguel Rodrigues Magalhães ([pg53598@alunos.uminho.pt](mailto:pg53598@alunos.uminho.pt))
**Orientação:** Professor Orlando Manuel Oliveira Belo
**Licença:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

---

## Sobre o projeto

Este trabalho propõe um **data warehouse dimensional sensível ao sentimento**, aplicado ao domínio do turismo e da hotelaria em Portugal, que integra três dimensões afetivas extraídas de texto não estruturado:

- **Polaridade:** orientação avaliativa da opinião (positiva, negativa ou neutra), entre −1.0 e +1.0
- **Subjetividade:** grau em que o texto exprime opinião em vez de facto, entre 0.0 e 1.0
- **Emoção:** intensidade das oito emoções primárias de Plutchik (alegria, confiança, medo, surpresa, tristeza, aversão, raiva e antecipação), cada uma entre 0.0 e 1.0

A análise de sentimentos tem estado tradicionalmente confinada à classificação da polaridade, o que reduz a riqueza da expressão humana a um único rótulo. Duas avaliações igualmente negativas podem refletir raiva perante um funcionário rude ou desilusão perante um serviço abaixo das expectativas, situações que pedem respostas de negócio distintas. Por outro lado, os armazéns de dados oferecem mecanismos maduros de integração e análise multidimensional, mas raramente tratam a informação afetiva como um elemento analítico de primeira ordem. Este trabalho aproxima as duas áreas, modelando polaridade, subjetividade e emoção como medidas analíticas com o mesmo rigor aplicado aos dados de negócio convencionais, segundo a metodologia de modelação dimensional de Kimball.

O trabalho segue a metodologia **Design Science Research** (Hevner et al., 2004), desde a revisão do estado da arte até um protótipo funcional, avaliado através de consultas analíticas e de duas demonstrações centradas em perfis de decisores.

## Objetivos

**Objetivo geral:** desenhar e validar um data warehouse sensível ao sentimento, capaz de integrar polaridade, subjetividade e emoção extraídas de texto não estruturado, de forma a suportar um processamento analítico mais rico e expressivo num ambiente multidimensional.

**Objetivos específicos:**

1. Rever e analisar técnicas de análise de sentimentos e de emoções, identificando abordagens adequadas à integração estruturada em ambientes analíticos.
2. Desenhar um modelo concetual e dimensional que represente explicitamente as dimensões afetivas.
3. Desenvolver processos de ETL que integrem no data warehouse dados enriquecidos com sentimento a partir de fontes textuais não estruturadas.
4. Implementar um protótipo de data warehouse que suporte processamento analítico sensível ao sentimento.
5. Validar a solução através de consultas analíticas executadas sobre o protótipo populado.

## Modelo dimensional

O modelo segue os quatro passos de Kimball (processo de negócio, grão, dimensões e factos). O processo de negócio é a **avaliação de uma característica específica de um serviço turístico**, expressa numa avaliação de utilizador.

### Grão

> Uma observação de sentimento associada a um aspeto específico extraído de uma única avaliação de um serviço turístico ou de hotelaria.

Uma avaliação que refira a limpeza, o pessoal e o pequeno-almoço gera, por isso, três registos na tabela de factos, cada um com as suas próprias medidas afetivas. Agregações que pretendam refletir o sentimento global de um serviço devem agrupar primeiro por avaliação, para que avaliações com mais aspetos não pesem mais do que as restantes.

### Dimensões

O modelo tem **sete dimensões**: cinco ligadas diretamente à tabela de factos e duas *outriggers*, ligadas através de outra dimensão porque descrevem uma propriedade dessa dimensão e não da observação.

| Dimensão | Ligação | Tipo | Descrição |
|---|---|---|---|
| `D_Date` | Tabela de factos | Calendário | Um registo por dia (janela 2022–2026). Hierarquias Ano → Trimestre → Mês → Dia e Ano → Estação → Mês → Dia |
| `D_Service` | Tabela de factos | **SCD Tipo 2** | Serviço avaliado (alojamento, restauração e bares, pontos turísticos), com categoria, subcategoria, classificação oficial e nível de preço. Versões controladas por `valid_from`, `valid_to` e `is_current` |
| `D_Aspect` | Tabela de factos | SCD Tipo 1 | Taxonomia controlada de aspetos, agrupada em seis categorias: Location, Physical Environment, Staff and Service, Core Offering, Value and Pricing e Experience and Atmosphere |
| `D_Review` | Tabela de factos | Dimensão versionada | Avaliação de origem: texto, idioma e classificação por estrelas atribuída pelo utilizador. As edições são preservadas através de `review_group_id` e `is_edit` |
| `D_Platform` | Tabela de factos | SCD Tipo 1 | Plataforma de origem (sites de avaliações, plataforma de reservas, redes sociais) |
| `D_Location` | *Outrigger* via `D_Service` | Estática | Hierarquia geográfica portuguesa Região (NUTS II) → Distrito → Município, com os 308 municípios do país |
| `D_Travel_Segment` | *Outrigger* via `D_Review` | Estática | Perfil do viajante: nacionalidade, faixa etária, género, tipo de grupo de viagem e propósito da viagem |

Algumas decisões de modelação a destacar:

- **A emoção não é uma dimensão.** Os valores emocionais são resultados derivados e podem coexistir na mesma observação, pelo que são guardados como oito medidas numéricas independentes. Uma dimensão obrigaria a escolher uma emoção dominante, perdendo o seu caráter multidimensional.
- **A classificação por estrelas do utilizador fica em `D_Review`** e não como medida, porque é um juízo ao nível da avaliação e não respeita o grão ao nível do aspeto. Não deve ser confundida com o atributo `star_rating` de `D_Service`, que guarda a classificação oficial do estabelecimento.
- **`D_Review` é uma dimensão versionada.** Ao contrário do SCD Tipo 2, que acompanha alterações a atributos descritivos, uma avaliação editada é tratada como um objeto analítico distinto, ligado à original pelo mesmo `review_group_id`.

### Tabela de factos: `F_Aspect_Sentiment_Observation`

Cinco chaves estrangeiras (`date_key`, `service_key`, `review_key`, `aspect_key`, `platform_key`) e doze medidas decimais, agregadas por média:

| Grupo | Medidas | Intervalo |
|---|---|---|
| Polaridade | `polarity_score` | −1.0 a +1.0 |
| Subjetividade | `subjectivity_score` | 0.0 a 1.0 |
| Emoção | `joy_score`, `trust_score`, `fear_score`, `surprise_score`, `sadness_score`, `disgust_score`, `anger_score`, `anticipation_score` | 0.0 a 1.0 (0 = emoção não expressa) |
| Medidas de apoio | `sentiment_strength` = \|polaridade\| × subjetividade | 0.0 a 1.0 |
| | `model_confidence` (aceita nulos) | 0.0 a 1.0 |

`model_confidence` fica nulo em todas as observações do protótipo, porque nem o VADER nem o TextBlob devolvem uma estimativa de confiança. A coluna mantém-se no esquema para que uma ferramenta de derivação que a produza a possa preencher sem alterações estruturais.

## Processo de ETL

O ETL tem duas responsabilidades que o distinguem de um processo convencional: **gerar** as medidas afetivas, que não existem nos dados de origem, e **mudar o grão** de uma linha por avaliação para uma linha por aspeto.

**Extração.** Os dados de origem (avaliações, perfis de serviços e metadados das plataformas) chegam numa tabela bruta desnormalizada, `RAW_REVIEW`. Cada execução faz uma extração completa e reconstrói a base de dados a partir de um ficheiro vazio, garantindo reprodutibilidade. A validação de entrada é imposta pelo próprio esquema de *staging* (identificadores únicos e campos obrigatórios).

**Transformação.** Dois fluxos correm em paralelo e convergem na etapa de conformidade:

1. **Enriquecimento do texto.** Cada avaliação é dividida em frases com o *tokenizer* de frases do NLTK. Cada frase é associada a um aspeto através de um dicionário de palavras-chave, com correspondência de palavras completas reduzidas ao radical pelo *stemmer* de Porter (expressões de várias palavras primeiro, sem contar a mesma palavra duas vezes). Um filtro sensível à categoria descarta aspetos que não podem ocorrer na categoria do serviço. Por fim, cada frase recebe as suas medidas afetivas:

   | Ferramenta | Medida |
   |---|---|
   | **VADER** (Hutto & Gilbert, 2014) | Polaridade (*compound score*) |
   | **TextBlob** | Subjetividade |
   | **NRC Emotion Lexicon** (Mohammad & Turney, 2013) | As oito emoções de Plutchik |

   Quando uma frase é claramente negativa (polaridade abaixo de −0.1) e o NRC não deteta nenhuma emoção negativa, é consultado um léxico suplementar de termos do domínio ausentes do NRC (por exemplo, "failed" ou "deceptive"), que nunca se sobrepõe a uma pontuação já atribuída pelo NRC.

2. **Metadados estruturados.** Normalização e classificação dos atributos de serviços, plataformas, localizações, perfis de viajante e versões das avaliações.

**Conformidade e carga.** As observações ao nível do aspeto ficam na tabela intermédia `TRANSFORMED_OBSERVATIONS`. As dimensões são carregadas por ordem de dependência e, por fim, a tabela de factos, com resolução das cinco chaves substitutas. A chave do serviço é resolvida temporalmente, escolhendo a versão SCD Tipo 2 cuja janela de validade contém a data da avaliação. Quando duas frases da mesma avaliação correspondem ao mesmo aspeto, as suas medidas são agregadas por média numa única observação, respeitando o grão.

## Protótipo

- **Linguagem:** Python
- **SGBD:** SQLite (ficheiro único, portátil, sem servidor)
- **Derivação de sentimento:** VADER, TextBlob e NRC Emotion Lexicon, chamados diretamente na fase de transformação, sem passos intermédios de exportação ou importação

### Dataset sintético

Todos os dados são gerados sinteticamente, evitando questões de direitos de autor, licenciamento e privacidade associadas a avaliações reais.

- **80 serviços:** 40 alojamentos, 24 restaurantes ou bares e 16 pontos turísticos, distribuídos por 22 municípios que cobrem as sete regiões de `D_Location`, incluindo os Açores
- **5 plataformas:** sites de avaliações, uma plataforma de reservas e uma rede social
- **1.000 avaliações** em 900 *threads* distintas, 100 das quais com uma versão editada, entre 2022 e 2025
- **Perfis de sentimento por serviço:** 48 maioritariamente positivos, 20 mistos e 12 maioritariamente negativos, para garantir contraste real na análise
- **3 serviços com alteração real de um atributo** (classificação oficial ou nível de preço) a meio do período, para exercitar a lógica SCD Tipo 2
- O texto é montado a partir de uma biblioteca de fragmentos de frase etiquetados por aspeto e nível de sentimento, cada um escrito em duas formulações alternativas. A segunda formulação serve também de conjunto de teste para a identificação de aspetos.
- Os perfis apenas orientam a escolha dos fragmentos. As medidas guardadas são derivadas de forma independente pelas três ferramentas a partir do texto final.
- Geração determinística com *seed* fixa (42): o dataset e o warehouse são reproduzidos de forma idêntica em cada execução

### Pipeline (7 etapas, execução única via `run_pipeline.py`)

| Etapa | Ficheiro(s) | Função |
|---|---|---|
| 1. Criação do esquema | `schema_warehouse.sql`, `schema_raw.sql` | Cria as 8 tabelas do DW e as 2 tabelas da camada bruta |
| 2. Dimensões independentes | `load_dim_date.py`, `load_dim_aspect.py`, `load_dim_location.py`, `load_dim_location_municipalities.py` | Popula `D_Date`, `D_Aspect` e `D_Location` |
| 3. Geração das avaliações em bruto | `extract_generate_raw_reviews.py`, `extract_source_services.py`, `extract_source_platforms.py`, `extract_source_fragments.py` | Gera o dataset sintético descrito acima |
| 4. Dicionário de palavras-chave | `transform_aspect_keywords.py` | Popula o dicionário de deteção de aspetos e define os aspetos permitidos por categoria de serviço |
| 5. Transformação | `transform_reviews.py` | Divide as avaliações em frases, identifica aspetos com o filtro sensível à categoria e deriva as medidas de sentimento (tabela intermédia `TRANSFORMED_OBSERVATIONS`) |
| 6. Dimensões dependentes | `load_dim_platform.py`, `load_dim_service.py`, `load_dim_travel_segment.py`, `load_dim_review.py` | Popula `D_Platform`, `D_Service`, `D_Travel_Segment` e `D_Review` |
| 7. Carga da tabela de factos | `load_fact_aspect_sentiment.py` | Resolve as cinco chaves das dimensões e popula `F_Aspect_Sentiment_Observation` |

O warehouse resultante contém 2.730 observações na tabela de factos e 83 registos em `D_Service` (80 serviços, três deles com duas versões).

### Validação da identificação de aspetos

A identificação de aspetos é o passo do ETL desenhado neste trabalho, e não delegado numa ferramenta estabelecida, pelo que a sua exatidão foi verificada contra o aspeto conhecido de cada fragmento (`evaluation_aspect_extraction.py`):

| Conjunto de fragmentos | Dicionário | Corretos |
|---|---|---|
| Conjunto 1 (desenvolvimento) | Desenvolvimento (197 palavras-chave) | 96,2% |
| Conjunto 2 (não visto) | Desenvolvimento (197 palavras-chave) | 59,7% |
| Conjunto 1 | Produção (238 palavras-chave) | 96,2% |
| Conjunto 2 (após manutenção) | Produção (238 palavras-chave) | 89,5% |

No warehouse populado, **96,1%** das 2.737 observações carregadas têm o aspeto correto. A queda para 59,7% em formulações não vistas é uma propriedade inerente à identificação por dicionário: um *matcher* lexical só reconhece um aspeto através das palavras que lhe foram dadas.

## Avaliação

O protótipo foi avaliado executando uma consulta SQL real para cada um dos **dez casos de uso analíticos** (UC1 a UC10), organizados em três grupos:

- **Análise estratégica e comparativa** (UC1 a UC4): sentimento por categoria de serviço, emoção por região e município, consistência regional entre categorias e evolução ao longo das estações
- **Análise ao nível do aspeto e operacional** (UC5 a UC7): aspetos associados a sentimento negativo, emoções predominantes por tipo de serviço e sentimento antes e depois de uma alteração ao serviço (SCD Tipo 2)
- **Análise afetiva e de segmentação** (UC8 a UC10): influência da subjetividade, interação entre polaridade, subjetividade e emoção e diferenças entre tipos de viajante

Além dos casos de uso:

- **Extensibilidade:** análises por nacionalidade e faixa etária respondidas sem acrescentar qualquer coluna, tabela ou relação ao esquema.
- **Comparação com representações mais simples:**
  - *Só estrelas:* 99 das 652 avaliações com 4 ou mais estrelas (15,2%) contêm pelo menos um aspeto claramente negativo.
  - *Médias ao nível da avaliação:* achatariam uma diferença média de 0.531 entre o melhor e o pior aspeto de cada avaliação.
  - *Só polaridade:* observações com a mesma polaridade apresentam perfis emocionais distintos (por exemplo, tristeza e aversão num caso, apenas aversão noutro).
- **Demonstrações com decisores** (Capítulo 8), duas investigações completas conduzidas com operações OLAP convencionais:
  - *Ana Ferreira*, analista de marketing regional: restaurantes e bares do Algarve, do nível da categoria até à propriedade e ao texto das avaliações
  - *Miguel Santos*, gestor de um programa nacional de qualidade de serviço: a raiva nas reclamações, até aos custos ocultos como principal fonte de raiva

### Limitações identificadas

Todas as limitações encontradas dizem respeito às ferramentas de derivação e identificação, e não à estrutura dimensional, podendo ser resolvidas sem redesenhar o warehouse:

- Sensibilidade do VADER à negação e a frases negativas formuladas de forma positiva
- Lacunas de cobertura do NRC: das 360 observações claramente negativas, 40,0% não recebiam nenhuma emoção negativa do NRC isolado, valor reduzido para 26,9% com o léxico suplementar
- Generalização limitada do dicionário de aspetos a formulações não vistas
- Uso de dados sintéticos, que garante contraste controlado mas não substitui avaliações reais

## Estrutura da dissertação

1. **Introduction:** contexto, motivação, objetivos e processo de trabalho
2. **Sentiment-Aware Data Warehouse:** estado da arte em análise de sentimentos, subjetividade e emoção, sentimento como dado analítico, data warehousing e abordagens existentes
3. **A Sentiment-Aware Data Warehouse:** domínio, cenário, *stakeholders*, casos de uso e requisitos
4. **Data Warehouse Design Methodology:** processo de negócio, grão, dimensões, factos e esquemas
5. **Data Integration Process:** extração, transformação, mapeamentos *source-to-target* e carga
6. **Prototype Implementation:** tecnologias, dataset sintético, pipeline e validação da identificação de aspetos
7. **Analytical Evaluation:** casos de uso, extensibilidade e comparação com representações mais simples
8. **Stakeholder Demonstration:** as duas investigações com decisores
9. **Conclusions and Future Work**

## Estrutura do repositório (sugerida)

```
.
├── sql/
│   ├── schema_warehouse.sql                   # Esquema do DW (8 tabelas)
│   └── schema_raw.sql                         # Esquema da camada bruta (2 tabelas)
├── src/
│   ├── run_pipeline.py                        # Orquestração das 7 etapas
│   ├── load_dim_date.py
│   ├── load_dim_aspect.py
│   ├── load_dim_location.py
│   ├── load_dim_location_municipalities.py
│   ├── extract_generate_raw_reviews.py
│   ├── extract_source_services.py
│   ├── extract_source_platforms.py
│   ├── extract_source_fragments.py
│   ├── transform_aspect_keywords.py
│   ├── transform_reviews.py
│   ├── load_dim_platform.py
│   ├── load_dim_service.py
│   ├── load_dim_travel_segment.py
│   ├── load_dim_review.py
│   └── load_fact_aspect_sentiment.py
├── evaluation/
│   ├── evaluation_aspect_extraction.py        # Validação da identificação de aspetos
│   ├── walkthrough_ana_algarve_restaurants.py
│   └── walkthrough_miguel_national_complaint_anger.py
├── docs/                                      # Dissertação e figuras
└── README.md
```

## Como executar

```bash
# 1. Instalar dependências
pip install vaderSentiment textblob nltk

# 2. Correr o pipeline completo (esquema, dimensões, ETL e factos)
python src/run_pipeline.py

# 3. (Opcional) Validar a identificação de aspetos
python evaluation/evaluation_aspect_extraction.py
```

No final, obtém-se um ficheiro SQLite único e portátil com o data warehouse totalmente populado, pronto a explorar com SQL ou ferramentas OLAP.

## Palavras-chave

Análise de sentimentos · Armazéns de dados · Emoção · Polaridade · Subjetividade

## Bibliografia principal

- Hevner, A. R., March, S. T., Park, J., & Ram, S. (2004). Design science in information systems research. *MIS Quarterly, 28*(1), 75–106. https://doi.org/10.2307/25148625
- Hutto, C., & Gilbert, E. (2014). VADER: A parsimonious rule-based model for sentiment analysis of social media text. *Proceedings of the International AAAI Conference on Web and Social Media, 8*(1), 216–225. https://doi.org/10.1609/icwsm.v8i1.14550
- Kimball, R., & Ross, M. (2013). *The data warehouse toolkit: The definitive guide to dimensional modeling* (3rd ed.). John Wiley & Sons.
- Liu, B. (2012). *Sentiment analysis and opinion mining*. Morgan & Claypool. https://doi.org/10.2200/S00416ED1V01Y201204HLT016
- Mohammad, S. M. (2021). Sentiment analysis: Automatically detecting valence, emotions, and other affectual states from text. In H. L. Meiselman (Ed.), *Emotion measurement* (2nd ed., pp. 323–379). Elsevier. https://doi.org/10.1016/B978-0-12-821124-3.00011-9
- Mohammad, S. M., & Turney, P. D. (2013). Crowdsourcing a word-emotion association lexicon. *Computational Intelligence, 29*(3), 436–465. https://doi.org/10.1111/j.1467-8640.2012.00460.x
- Plutchik, R. (1980). A general psychoevolutionary theory of emotion. In R. Plutchik & H. Kellerman (Eds.), *Theories of emotion* (pp. 3–33). Academic Press. https://doi.org/10.1016/B978-0-12-558701-3.50007-7
