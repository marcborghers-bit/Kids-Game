-- Hoeveel verschillende toestellen er speelden, per taal. Het toestel onthoudt zelf of het al geteld is: hier staan alleen totalen.
CREATE TABLE speler (
  periode TEXT NOT NULL,                   -- JJJJ-MM-DD, JJJJ-MM of 'ooit'
  taal TEXT NOT NULL,                      -- nl, fr of en
  aantal INTEGER NOT NULL,
  PRIMARY KEY (periode, taal)
);
