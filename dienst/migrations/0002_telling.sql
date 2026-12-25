-- Alleen dagtotalen: niets over een toestel of een kind.
CREATE TABLE telling (
  dag TEXT PRIMARY KEY,                    -- JJJJ-MM-DD
  web INTEGER NOT NULL DEFAULT 0,          -- toestellen die het spel voor het eerst in een browser openden
  app INTEGER NOT NULL DEFAULT 0,          -- toestellen die het voor het eerst via het icoon openden
  beurt INTEGER NOT NULL DEFAULT 0         -- speelbeurten
);
-- geheime code voor het overzicht op /cijfers
INSERT OR IGNORE INTO instelling VALUES ('cijfers', lower(hex(randomblob(12))));
