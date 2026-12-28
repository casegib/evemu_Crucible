#include "eve-test.h"

#include "EVE_Roles.h"

int utils_PyLongHashTest(int argc, char* argv[])
{
    // The default session role and Acct::Role::SLASH once shared a hash, so an
    // account with exactly the SLASH role was silently kept as a normal player.
    const int64 roles[] = {
        Acct::Role::PLAYER | Acct::Role::NEWBIE, Acct::Role::STD, Acct::Role::VIP,
        Acct::Role::SLASH, Acct::Role::CREATOR, Acct::Role::DEV, Acct::Role::BOSS
    };
    const size_t count = sizeof(roles) / sizeof(roles[0]);

    PyDict* dict = new PyDict();
    for (size_t i = 0; i < count; ++i)
        dict->SetItem(new PyLong(roles[i]), new PyInt(i));

    bool ok = (dict->size() == count);
    if (!ok)
        ::printf("Only %zu of %zu roles are distinct dictionary keys.\n", static_cast<size_t>(dict->size()), count);
    PyDecRef(dict);

    // -1 and -2 share a hash in Python, but they are different keys.
    dict = new PyDict();
    dict->SetItem(new PyInt(-1), new PyInt(1));
    dict->SetItem(new PyInt(-2), new PyInt(2));
    dict->SetItem(new PyLong(-1), new PyInt(3));
    PyInt* minusOne = new PyInt(-1);
    if (dict->size() != 2 || PyRep::IntegerValue(dict->GetItem(minusOne)) != 3) {
        ::printf("-1 and -2 are not distinct dictionary keys.\n");
        ok = false;
    }
    PyDecRef(minusOne);
    PyDecRef(dict);

    // Equal numbers have to hash equally, whichever integer type holds them.
    for (int32 value : {0, 1, -1, -2, 300, 140000030, 2147483647, -2147483647 - 1}) {
        PyInt* asInt = new PyInt(value);
        PyLong* asLong = new PyLong(value);
        if (asInt->hash() != asLong->hash()) {
            ::printf("PyInt and PyLong disagree on %d.\n", value);
            ok = false;
        }
        PyDecRef(asInt);
        PyDecRef(asLong);
    }
    return ok ? EXIT_SUCCESS : EXIT_FAILURE;
}
