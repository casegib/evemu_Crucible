/*
    ------------------------------------------------------------------------------------
    LICENSE:
    ------------------------------------------------------------------------------------
    This file is part of EVEmu: EVE Online Server Emulator
    Copyright 2006 - 2021 The EVEmu Team
    For the latest information visit https://evemu.dev
    ------------------------------------------------------------------------------------
    This program is free software; you can redistribute it and/or modify it under
    the terms of the GNU Lesser General Public License as published by the Free Software
    Foundation; either version 2 of the License, or (at your option) any later
    version.

    This program is distributed in the hope that it will be useful, but WITHOUT
    ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
    FOR A PARTICULAR PURPOSE. See the GNU Lesser General Public License for more details.

    You should have received a copy of the GNU Lesser General Public License along with
    this program; if not, write to the Free Software Foundation, Inc., 59 Temple
    Place - Suite 330, Boston, MA 02111-1307, USA, or go to
    http://www.gnu.org/copyleft/lesser.txt.
    ------------------------------------------------------------------------------------
*/

#ifndef EVE_CHARACTER_FITTING_DB_H
#define EVE_CHARACTER_FITTING_DB_H

#include "ServiceDB.h"

/**
 * @brief Storage of saved ship fittings
 *
 * Shared by charFittingMgr and corpFittingMgr, which take the same calls and
 * differ only in who owns the fittings. Callers check access to ownerID first.
 * Every method throws a CustomError that the client shows if it cannot finish.
 */
class FittingDB
: public ServiceDB
{
public:
    /** @return dict of fittingID to util.KeyVal */
    static PyRep* GetFittings(uint32 ownerID);
    /** @return the new fittingID */
    static PyRep* SaveFitting(uint32 ownerID, PyRep* fitting);
    /** @return list of util.KeyVal with tempFittingID and realFittingID */
    static PyRep* SaveManyFittings(uint32 ownerID, PyDict* fittings);
    static void DeleteFitting(uint32 ownerID, uint32 fittingID);
    static void UpdateNameAndDescription(uint32 ownerID, uint32 fittingID, PyRep* name, PyRep* description);

private:
    struct Fitting {
        uint32 shipTypeID;
        std::string name;
        std::string description;
        std::string fitData;
    };

    static Fitting ParseFitting(PyRep* rep);
    static std::string ParseName(PyRep* rep);
    static std::string ParseDescription(PyRep* rep);
    static uint32 InsertFitting(uint32 ownerID, const Fitting& fitting);
};

#endif  // EVE_CHARACTER_FITTING_DB_H
