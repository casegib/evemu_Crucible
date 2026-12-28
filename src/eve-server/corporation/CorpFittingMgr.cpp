/*
 *
 *
 * note:  these will be same calls as in charFittingMgr
 */



#include "eve-server.h"


#include "Client.h"
#include "corporation/CorpFittingMgr.h"
#include "character/FittingDB.h"

CorpFittingMgr::CorpFittingMgr() :
    Service("corpFittingMgr", eAccessLevel_Corporation)
{
    this->Add("GetFittings", &CorpFittingMgr::GetFittings);
    this->Add("SaveFitting", &CorpFittingMgr::SaveFitting);
    this->Add("SaveManyFittings", &CorpFittingMgr::SaveManyFittings);
    this->Add("DeleteFitting", &CorpFittingMgr::DeleteFitting);
    this->Add("UpdateNameAndDescription", &CorpFittingMgr::UpdateNameAndDescription);
}

static void CheckMember(Client* client, int32 ownerID)
{
    if (ownerID != client->GetCorporationID())
        throw CustomError("You can only use the fittings of your own corporation.");
}

static void CheckManager(Client* client, int32 ownerID)
{
    CheckMember(client, ownerID);
    if ((client->GetCorpRole() & (Corp::Role::Director | Corp::Role::FittingManager)) == 0)
        throw CustomError("You need the Fitting Manager role to change corporation fittings.");
}

PyResult CorpFittingMgr::GetFittings(PyCallArgs &call, PyInt* ownerID)
{
    _log(CORP__CALL, "CorpFittingMgr::Handle_GetFittings()");
    call.Dump(CORP__CALL_DUMP);

    CheckMember(call.client, ownerID->value());
    return FittingDB::GetFittings(ownerID->value());
}

PyResult CorpFittingMgr::SaveFitting(PyCallArgs &call, PyInt* ownerID, PyObject* fitting)
{
    _log(CORP__CALL, "CorpFittingMgr::Handle_SaveFitting()");
    call.Dump(CORP__CALL_DUMP);

    CheckManager(call.client, ownerID->value());
    return FittingDB::SaveFitting(ownerID->value(), fitting);
}

PyResult CorpFittingMgr::SaveManyFittings(PyCallArgs &call, PyInt* ownerID, PyDict* fittingsToSave)
{
    _log(CORP__CALL, "CorpFittingMgr::Handle_SaveManyFittings()");
    call.Dump(CORP__CALL_DUMP);

    CheckManager(call.client, ownerID->value());
    return FittingDB::SaveManyFittings(ownerID->value(), fittingsToSave);
}

PyResult CorpFittingMgr::DeleteFitting(PyCallArgs &call, PyInt* ownerID, PyInt* fittingID)
{
    _log(CORP__CALL, "CorpFittingMgr::Handle_DeleteFitting()");
    call.Dump(CORP__CALL_DUMP);

    CheckManager(call.client, ownerID->value());
    FittingDB::DeleteFitting(ownerID->value(), fittingID->value());
    return nullptr;
}

PyResult CorpFittingMgr::UpdateNameAndDescription(PyCallArgs &call, PyInt* fittingID, PyInt* ownerID, PyRep* name, PyRep* description)
{
    _log(CORP__CALL, "CorpFittingMgr::Handle_UpdateNameAndDescription()");
    call.Dump(CORP__CALL_DUMP);

    CheckManager(call.client, ownerID->value());
    FittingDB::UpdateNameAndDescription(ownerID->value(), fittingID->value(), name, description);
    return nullptr;
}
