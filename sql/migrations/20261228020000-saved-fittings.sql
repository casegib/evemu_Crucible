-- +migrate Up
-- Saved ship fittings of characters and corporations. ownerID is either one.
-- fitData holds one "typeID:flag:quantity" entry per item, separated by ";",
-- so that a fitting is always written in a single statement.
CREATE TABLE savedFittings (
    fittingID INT UNSIGNED NOT NULL AUTO_INCREMENT,
    ownerID INT UNSIGNED NOT NULL,
    shipTypeID INT UNSIGNED NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    fitData MEDIUMTEXT NOT NULL,
    PRIMARY KEY (fittingID),
    KEY savedFittings_owner (ownerID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

-- +migrate Down
DROP TABLE savedFittings;
