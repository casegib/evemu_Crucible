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

#include "eve-server.h"

#include "character/FittingDB.h"
#include "inventory/ItemFactory.h"
#include "inventory/InventoryItem.h"
#include "inventory/ItemType.h"

namespace {
    // Sizes of the name and description columns, in bytes.
    const size_t maxNameLength = 255;
    const size_t maxDescriptionLength = 65535;

    // Far above what a ship can hold. It only bounds what a client can store.
    const size_t maxFittingItems = 1000;

    bool ReadNumber(PyRep* rep, int64 min, int32& into) {
        if (rep == nullptr or !(rep->IsInt() or rep->IsLong()))
            return false;
        const int64 value = PyRep::IntegerValue(rep);
        if (value < min or value > INT32_MAX)
            return false;
        into = static_cast<int32>(value);
        return true;
    }

    // The items of a tuple or a list, whichever the client sent.
    const std::vector<PyRep*>* GetSequence(PyRep* rep) {
        if (rep != nullptr and rep->IsTuple())
            return &rep->AsTuple()->items;
        if (rep != nullptr and rep->IsList())
            return &rep->AsList()->items;
        return nullptr;
    }

    PyList* DecodeFitData(const char* text) {
        PyList* list = new PyList();
        std::istringstream stream(text);
        std::string entry;
        while (std::getline(stream, entry, ';')) {
            int32 typeID(0), flag(0), quantity(0);
            if (sscanf(entry.c_str(), "%d:%d:%d", &typeID, &flag, &quantity) != 3) {
                _log(DATABASE__ERROR, "Skipping malformed saved fitting entry '%s'.", entry.c_str());
                continue;
            }
            list->AddItem(new_tuple(new PyInt(typeID), new PyInt(flag), new PyInt(quantity)));
        }
        return list;
    }
}

PyRep* FittingDB::GetFittings(uint32 ownerID)
{
    DBQueryResult res;
    if (!sDatabase.RunQuery(res,
        "SELECT fittingID, shipTypeID, name, description, fitData"
        " FROM savedFittings WHERE ownerID = %u", ownerID))
    {
        codelog(DATABASE__ERROR, "Failed to load fittings of %u: %s", ownerID, res.error.c_str());
        throw CustomError("Your saved fittings could not be loaded.");
    }

    PyDict* fittings = new PyDict();
    DBResultRow row;
    while (res.GetRow(row)) {
        PyDict* fitting = new PyDict();
        fitting->SetItemString("fittingID", new PyInt(row.GetUInt(0)));
        fitting->SetItemString("ownerID", new PyInt(ownerID));
        fitting->SetItemString("shipTypeID", new PyInt(row.GetUInt(1)));
        fitting->SetItemString("name", new PyWString(std::string(row.GetText(2))));
        fitting->SetItemString("description", new PyWString(std::string(row.GetText(3))));
        fitting->SetItemString("fitData", DecodeFitData(row.GetText(4)));
        fittings->SetItem(new PyInt(row.GetUInt(0)), new PyObject("util.KeyVal", fitting));
    }
    return fittings;
}

PyRep* FittingDB::SaveFitting(uint32 ownerID, PyRep* fitting)
{
    return new PyInt(InsertFitting(ownerID, ParseFitting(fitting)));
}

PyRep* FittingDB::SaveManyFittings(uint32 ownerID, PyDict* fittings)
{
    // Read all of them first, so that a bad one stops the call before anything is saved.
    std::vector<std::pair<int32, Fitting>> parsed;
    for (const auto& cur : *fittings) {
        int32 tempID(0);
        if (!ReadNumber(cur.first, INT32_MIN, tempID))
            throw CustomError("The fittings could not be read, so they were not saved.");
        parsed.emplace_back(tempID, ParseFitting(cur.second));
    }

    std::vector<uint32> saved;
    try {
        for (const auto& cur : parsed)
            saved.push_back(InsertFitting(ownerID, cur.second));
    } catch (...) {
        for (uint32 fittingID : saved)
            DeleteFitting(ownerID, fittingID);
        throw;
    }

    PyList* result = new PyList();
    for (size_t i = 0; i < parsed.size(); ++i) {
        PyDict* ids = new PyDict();
        ids->SetItemString("tempFittingID", new PyInt(parsed[i].first));
        ids->SetItemString("realFittingID", new PyInt(saved[i]));
        result->AddItem(new PyObject("util.KeyVal", ids));
    }
    return result;
}

void FittingDB::DeleteFitting(uint32 ownerID, uint32 fittingID)
{
    DBerror err;
    if (!sDatabase.RunQuery(err,
        "DELETE FROM savedFittings WHERE fittingID = %u AND ownerID = %u", fittingID, ownerID))
    {
        codelog(DATABASE__ERROR, "Failed to delete fitting %u of %u: %s", fittingID, ownerID, err.c_str());
        throw CustomError("The fitting could not be deleted.");
    }
}

void FittingDB::UpdateNameAndDescription(uint32 ownerID, uint32 fittingID, PyRep* name, PyRep* description)
{
    std::string eName, eDescription;
    sDatabase.DoEscapeString(eName, ParseName(name));
    sDatabase.DoEscapeString(eDescription, ParseDescription(description));

    DBerror err;
    if (!sDatabase.RunQuery(err,
        "UPDATE savedFittings SET name = '%s', description = '%s'"
        " WHERE fittingID = %u AND ownerID = %u",
        eName.c_str(), eDescription.c_str(), fittingID, ownerID))
    {
        codelog(DATABASE__ERROR, "Failed to update fitting %u of %u: %s", fittingID, ownerID, err.c_str());
        throw CustomError("The fitting could not be changed.");
    }
}

FittingDB::Fitting FittingDB::ParseFitting(PyRep* rep)
{
    // util.KeyVal with name, description, shipTypeID and fitData
    if (rep == nullptr or !rep->IsObject() or !rep->AsObject()->arguments()->IsDict())
        throw CustomError("The fitting could not be read, so it was not saved.");
    PyDict* values = rep->AsObject()->arguments()->AsDict();

    Fitting fitting;
    fitting.name = ParseName(values->GetItemString("name"));
    fitting.description = ParseDescription(values->GetItemString("description"));

    int32 shipTypeID(0);
    const ItemType* shipType(nullptr);
    if (ReadNumber(values->GetItemString("shipTypeID"), 1, shipTypeID) and shipTypeID <= UINT16_MAX)
        shipType = sItemFactory.GetType(shipTypeID);
    if (shipType == nullptr or shipType->categoryID() != EVEDB::invCategories::Ship)
        throw CustomError("The fitting has no valid ship type, so it was not saved.");
    fitting.shipTypeID = shipTypeID;

    // fitData is a list of (typeID, flag, quantity)
    const std::vector<PyRep*>* items = GetSequence(values->GetItemString("fitData"));
    if (items == nullptr or items->size() > maxFittingItems)
        throw CustomError("The items of the fitting could not be read, so it was not saved.");
    for (PyRep* cur : *items) {
        const std::vector<PyRep*>* item = GetSequence(cur);
        int32 typeID(0), flag(0), quantity(0);
        if (item == nullptr or item->size() != 3
            or !ReadNumber((*item)[0], 1, typeID)
            or !ReadNumber((*item)[1], 0, flag)
            or !ReadNumber((*item)[2], 1, quantity))
            throw CustomError("The items of the fitting could not be read, so it was not saved.");
        if (!fitting.fitData.empty())
            fitting.fitData += ';';
        fitting.fitData += std::to_string(typeID) + ':' + std::to_string(flag) + ':' + std::to_string(quantity);
    }
    return fitting;
}

std::string FittingDB::ParseName(PyRep* rep)
{
    const std::string name = PyRep::StringContent(rep);
    if (name.empty())
        throw CustomError("The fitting needs a name.");
    if (name.size() > maxNameLength)
        throw CustomError("The name of the fitting is too long.");
    return name;
}

std::string FittingDB::ParseDescription(PyRep* rep)
{
    const std::string description = PyRep::StringContent(rep);
    if (description.size() > maxDescriptionLength)
        throw CustomError("The description of the fitting is too long.");
    return description;
}

uint32 FittingDB::InsertFitting(uint32 ownerID, const Fitting& fitting)
{
    std::string eName, eDescription;
    sDatabase.DoEscapeString(eName, fitting.name);
    sDatabase.DoEscapeString(eDescription, fitting.description);

    DBerror err;
    uint32 fittingID(0);
    if (!sDatabase.RunQueryLID(err, fittingID,
        "INSERT INTO savedFittings (ownerID, shipTypeID, name, description, fitData)"
        " VALUES (%u, %u, '%s', '%s', '%s')",
        ownerID, fitting.shipTypeID, eName.c_str(), eDescription.c_str(), fitting.fitData.c_str()))
    {
        codelog(DATABASE__ERROR, "Failed to save a fitting of %u: %s", ownerID, err.c_str());
        throw CustomError("The fitting could not be saved.");
    }
    return fittingID;
}
