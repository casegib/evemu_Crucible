#include "eve-test.h"

#include "utils/utils_string.h"

namespace {
bool Check(const std::vector<int32>& ints, const std::string& start, const std::string& expected)
{
    std::string into(start);
    ListToINString(ints, into);
    // Compare the whole string, so that embedded or trailing NULs are caught.
    if (into == expected)
        return true;
    ::printf("ListToINString: expected '%s' (%zu bytes), got %zu bytes.\n", expected.c_str(), expected.size(), into.size());
    return false;
}
}

int utils_ListToINStringTest(int argc, char* argv[])
{
    if (!Check({140000030}, "", "140000030") ||
        !Check({1, 22, 60004450}, "", "1,22,60004450") ||
        !Check({2147483647, -2147483647 - 1}, "", "2147483647,-2147483648") ||
        !Check({7}, "5,", "5,7") ||
        !Check({}, "", ""))
        return EXIT_FAILURE;

    // GetMultiLocationsEx builds its query this way.
    std::string ids;
    ListToINString({140000030}, ids);
    const std::string query = "SELECT 1 WHERE itemID IN (" + ids + ")";
    if (std::string(query.c_str()) != "SELECT 1 WHERE itemID IN (140000030)") {
        ::puts("ListToINString: the query was cut short.");
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
