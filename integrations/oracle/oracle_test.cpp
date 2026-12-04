// Compile-and-run check for oracle.hpp against the real grammar table.
#include <fstream>
#include <iostream>
#include <sstream>

#include "oracle.hpp"

int main() {
    std::ifstream table_file("../grammar.v0.paths.tsv");
    std::stringstream table;
    table << table_file.rdbuf();
    const models_metadata::grammar grammar(table.str());

    std::ifstream doc_file("../../examples/facts/openai.gpt-6.1-sol.api.json");
    const auto doc = nlohmann::json::parse(doc_file);
    std::cout << "clean warnings: " << grammar.check(doc).size() << "\n";

    auto bad = doc;
    bad["bogus"] = 1;
    bad["rate_limits"] = {{"concurrency", {{"scope", "galaxy"}, {"requests", "many"}}}};
    for (const auto & warning : grammar.check(bad)) {
        std::cout << warning.path << ": " << warning.message << "\n";
    }
    std::cout << "listing warnings: "
              << grammar.check_listing_item({{"id", "m"},
                                             {"describedby", {{{"mediaType", "application/json"},
                                                               {"digest", "sha256:abc"},
                                                               {"size", 3}}}}})
                     .size()
              << "\n";
    return 0;
}
