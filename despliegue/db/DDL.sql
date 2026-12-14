DROP TABLE IF EXISTS ANALISIS;
DROP TABLE IF EXISTS EVALUACION;
DROP TABLE IF EXISTS QUEJAS;
DROP TABLE IF EXISTS TIPOS;

CREATE TABLE TIPOS (
    id          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_tipos PRIMARY KEY,
    nombre      VARCHAR(50)     NOT NULL CONSTRAINT UQ_tipos_nombre UNIQUE,
    descripcion NVARCHAR(255)   NULL
);

CREATE TABLE QUEJAS (
    id             INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_quejas PRIMARY KEY,
    formato        VARCHAR(10)     NOT NULL CONSTRAINT CHK_quejas_formato CHECK (formato IN ('texto', 'foto')),
    cola           VARCHAR(50)     NULL,
    prioridad      INT             NULL,
    texto_original NVARCHAR(MAX)   NULL,
    url_blob       NVARCHAR(500)   NULL,
    fecha          DATETIME2       NOT NULL CONSTRAINT DF_quejas_fecha DEFAULT (SYSUTCDATETIME()),
    procesada      BIT             NOT NULL CONSTRAINT DF_quejas_procesada DEFAULT (0)
);

CREATE TABLE ANALISIS (
    id_analisis     INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_analisis PRIMARY KEY,
    id_queja        INT             NOT NULL CONSTRAINT UQ_analisis_queja UNIQUE,
    texto_extraido  NVARCHAR(MAX)   NULL,
    idioma          VARCHAR(20)     NULL,
    texto_es        NVARCHAR(MAX)   NULL,
    sentimiento     VARCHAR(20)     NULL CONSTRAINT CHK_analisis_sentimiento CHECK (sentimiento IN ('positivo', 'neutro', 'negativo')),
    score_positivo  FLOAT           NULL,
    score_neutro    FLOAT           NULL,
    score_negativo  FLOAT           NULL,
    frases_clave    NVARCHAR(MAX)   NULL,
    id_tipo         INT             NULL,
    metodo_clasif   VARCHAR(20)     NULL CONSTRAINT CHK_analisis_metodo CHECK (metodo_clasif IN ('reglas', 'IA')),
    fecha_analisis  DATETIME2       NOT NULL CONSTRAINT DF_analisis_fecha DEFAULT (SYSUTCDATETIME()),
    error           NVARCHAR(MAX)   NULL,
    CONSTRAINT FK_analisis_queja FOREIGN KEY (id_queja) REFERENCES quejas (id),
    CONSTRAINT FK_analisis_tipo  FOREIGN KEY (id_tipo)  REFERENCES tipos (id)
);

CREATE TABLE EVALUACION (
    id_evaluacion   INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_evaluacion PRIMARY KEY,
    id_queja        INT             NOT NULL CONSTRAINT UQ_evaluacion_queja UNIQUE,
    tipo_correcto   VARCHAR(50)     NULL,
    texto_correcto  NVARCHAR(MAX)   NULL,
    CONSTRAINT FK_evaluacion_queja FOREIGN KEY (id_queja) REFERENCES quejas (id)
);