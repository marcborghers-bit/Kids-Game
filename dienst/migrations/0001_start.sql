-- Sleutels van toestellen staan hier alleen als hash. Van een verjaardag bewaren we dag en maand, nooit het jaar.
CREATE TABLE kind (
  id TEXT PRIMARY KEY,
  sleutel TEXT NOT NULL UNIQUE,
  naam TEXT NOT NULL,
  dag TEXT NOT NULL,                       -- MM-DD
  gemaakt TEXT NOT NULL,                   -- JJJJ-MM-DD
  gezien TEXT NOT NULL,                    -- laatste dag dat het spel open was
  gemeld INTEGER NOT NULL DEFAULT 0        -- laatste melding over ontvangen knuffels
);
CREATE INDEX kind_dag ON kind (dag);
CREATE TABLE toestel (
  sleutel TEXT PRIMARY KEY,
  endpoint TEXT NOT NULL,                  -- adres van de meldingendienst van Apple, Google, Mozilla of Microsoft
  gezien TEXT NOT NULL,
  gevraagd TEXT NOT NULL DEFAULT ''        -- laatste dag dat dit toestel de vraag kreeg
);
CREATE TABLE knuffel (
  nr INTEGER PRIMARY KEY AUTOINCREMENT,
  naar TEXT NOT NULL,
  van TEXT NOT NULL,
  naam TEXT NOT NULL,                      -- leeg als de afzender zijn naam niet deelt
  soort TEXT NOT NULL,
  dag TEXT NOT NULL,                       -- JJJJ-MM-DD
  UNIQUE (naar, van, dag)
);
CREATE INDEX knuffel_van ON knuffel (van);
CREATE TABLE instelling (k TEXT PRIMARY KEY, v TEXT NOT NULL);
