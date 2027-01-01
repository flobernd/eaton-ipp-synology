cmake_minimum_required(VERSION 3.15...4.0)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

add_compile_options("-Wall" "-Wextra" "-Werror" "-Wpedantic" "$<$<CONFIG:RELEASE>:-O3>")

project(
  ipp_nut_proxy
  VERSION 1.0
  LANGUAGES C
)

find_package(Threads REQUIRED)

add_executable(ipp_nut_proxy ipp_nut_proxy.c nut_handler.c)
target_link_libraries(ipp_nut_proxy PRIVATE Threads::Threads)
