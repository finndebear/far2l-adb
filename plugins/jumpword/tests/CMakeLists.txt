# This also builds standalone and uses the same JumpWordCore.hpp as the plugin.
cmake_minimum_required(VERSION 3.10)
project(jumpword_tests CXX)

add_executable(jumpword_tests test_jumpword.cpp)
set_target_properties(jumpword_tests PROPERTIES CXX_STANDARD 17)

enable_testing()
add_test(NAME jumpword_tests COMMAND jumpword_tests)
