#
# Windows CI harness for mulle-scion.
#
# There is no native Windows mulle-sde yet, so this harness fetches and builds
# the mulle-scion dependencies from GitHub in dependency order and then adds
# the mulle-scion checkout itself. It is meant to be configured with
# mulle-clang-cl inside an MSVC developer environment:
#
#   cmake -G Ninja -S .github/windows-ci -B kitchen \
#         -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=mulle-clang-cl
#
# Network access is required to fetch the dependencies and civetweb.
#


cmake_minimum_required( VERSION 3.30...99.99)

get_filename_component( CI_DIR "${CMAKE_CURRENT_LIST_DIR}" REALPATH)
get_filename_component( MULLE_SCION_SOURCE_DIR "${CI_DIR}/../.." REALPATH)
project( mulle-scion-windows-ci VERSION 0.1.0 LANGUAGES C)

# Keep the fetched sources in the build directory. This has to be set before
# include( FetchContent), which declares the same cache variable.
set( FETCHCONTENT_BASE_DIR "${CMAKE_CURRENT_BINARY_DIR}/_deps" CACHE PATH "where FetchContent stores dependency checkouts")

include( FetchContent)

set( DEPENDENCY_TAG "master" CACHE STRING "branch or tag to fetch the dependencies from")


# The MULLE_TRANSITIVE_* switches below have to be set before the dependency
# add_subdirectory() calls (FetchContent makes those), because each dependency
# reads them while it configures itself. All three on is transitive.
set( MULLE_TRANSITIVE_LINK_LIBRARIES ON)
set( MULLE_TRANSITIVE_SOURCE_INCLUDE   ON)
set( MULLE_TRANSITIVE_LINKER_FLAGS     ON)


# Compiler settings matching the other mulle CMake projects.
option( OBJC_TAO_DEBUG_DISABLED
        "Disable Objective-C TAO for debug builds"
        OFF)

string( TOUPPER "${CMAKE_BUILD_TYPE}" TMP_CONFIGURATION_NAME)
if( TMP_CONFIGURATION_NAME STREQUAL "DEBUG")
   if( NOT OBJC_TAO_DEBUG_DISABLED)
      add_definitions( "-fobjc-tao")
   endif()
else()
   add_definitions( "-DNS_BLOCK_ASSERTIONS")
endif()

# Switches the mulle projects would otherwise take from the cmake command line.
set( MULLE_OBJC_DEBUG_SUPPORT OFF CACHE BOOL "mulle-objc debug support")
set( CREATE_OBJC_DEPS_INC     OFF CACHE BOOL "create objc-deps.inc")

# Nested add_subdirectory() projects must not each create the same IDE helper
# targets (mulle_sde_reflect, mulle_sde_clean_all, and friends).
set( IDE_SUPPORT OFF CACHE BOOL "Disable mulle-sde IDE helper targets")


# Dependencies, in dependency order. FetchContent_MakeAvailable() clones (or
# reuses) the source under _deps/ and calls add_subdirectory() on it.
FetchContent_Declare( mulle-core
   GIT_REPOSITORY https://github.com/mulle-core/mulle-core.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( mulle-core)
include_directories( SYSTEM "${mulle-core_SOURCE_DIR}/src")
if( WIN32)
   # mulle-dlfcn.h includes <dlfcn.h> on Windows. mulle-core keeps that header
   # in dlfcn-win32/, which is beside its source include root rather than in it.
   include_directories( SYSTEM "${mulle-core_SOURCE_DIR}/dlfcn-win32")
endif()

FetchContent_Declare( mulle-core-all-load
   GIT_REPOSITORY https://github.com/mulle-core/mulle-core-all-load.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( mulle-core-all-load)
include_directories( SYSTEM "${mulle-core-all-load_SOURCE_DIR}/src")

FetchContent_Declare( mulle-objc-runtime
   GIT_REPOSITORY https://github.com/mulle-objc/mulle-objc-runtime.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( mulle-objc-runtime)

# MulleObjC is the first layer that includes a flattened library (the runtime),
# so the shared root is needed from here on.
include_directories( SYSTEM "${CMAKE_BINARY_DIR}/include")

FetchContent_Declare( MulleObjC
   GIT_REPOSITORY https://github.com/mulle-objc/MulleObjC.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleObjC)

FetchContent_Declare( MulleFoundationBase
   GIT_REPOSITORY https://github.com/MulleFoundation/MulleFoundationBase.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleFoundationBase)
include_directories( SYSTEM "${MulleFoundationBase_SOURCE_DIR}/src")

FetchContent_Declare( MulleFoundation
   GIT_REPOSITORY https://github.com/MulleFoundation/MulleFoundation.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleFoundation)
include_directories( SYSTEM "${MulleFoundation_SOURCE_DIR}/src")

FetchContent_Declare( MulleFoundation-startup
   GIT_REPOSITORY https://github.com/MulleFoundation/MulleFoundation-startup.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleFoundation-startup)

# MulleWebFoundation compiles against expat and zlib headers. Fetch and build
# pinned static copies so the CI build does not depend on system packages.
FetchContent_Declare( expat
   GIT_REPOSITORY https://github.com/libexpat/libexpat.git
   GIT_TAG        "R_2_7_4"
   GIT_SHALLOW    TRUE
   SOURCE_SUBDIR  expat
   EXCLUDE_FROM_ALL)
set( EXPAT_BUILD_TOOLS    OFF CACHE BOOL "" FORCE)
set( EXPAT_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set( EXPAT_BUILD_TESTS    OFF CACHE BOOL "" FORCE)
set( EXPAT_BUILD_DOCS     OFF CACHE BOOL "" FORCE)
set( EXPAT_BUILD_FUZZERS  OFF CACHE BOOL "" FORCE)
set( EXPAT_SHARED_LIBS    OFF CACHE BOOL "" FORCE)
FetchContent_MakeAvailable( expat)
# MulleWebFoundation's dependency probe looks for a target called expat.
# Wrap the fetched build target in an imported interface target so
# MulleWebFoundation's install(EXPORT) does not try to export it.
add_library( WEB_EXPAT INTERFACE IMPORTED GLOBAL)
set_target_properties( WEB_EXPAT PROPERTIES
   INTERFACE_INCLUDE_DIRECTORIES "${expat_SOURCE_DIR}/expat/lib;${expat_BINARY_DIR}"
   INTERFACE_LINK_LIBRARIES "$<BUILD_INTERFACE:expat>"
)
set( EXPAT_LIBRARY WEB_EXPAT)
set( EXPAT_INCLUDE_DIRS "${expat_SOURCE_DIR}/expat/lib" "${expat_BINARY_DIR}")
set( WEB_EXPAT_TARGET WEB_EXPAT)
set( WEB_EXPAT_STATIC ON)

FetchContent_Declare( zlib
   GIT_REPOSITORY https://github.com/madler/zlib.git
   GIT_TAG        "v1.3.1"
   GIT_SHALLOW    TRUE
   EXCLUDE_FROM_ALL)
set( ZLIB_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
FetchContent_MakeAvailable( zlib)
# MulleWebFoundation's dependency probe looks for a target called z, so it
# has to be told which zlib target to use (same wrapper as for expat).
add_library( WEB_ZLIB INTERFACE IMPORTED GLOBAL)
set_target_properties( WEB_ZLIB PROPERTIES
   INTERFACE_INCLUDE_DIRECTORIES "${zlib_SOURCE_DIR};${zlib_BINARY_DIR}"
   INTERFACE_LINK_LIBRARIES "$<BUILD_INTERFACE:zlibstatic>"
)
set( ZLIB_LIBRARY WEB_ZLIB)
set( ZLIB_INCLUDE_DIRS "${zlib_SOURCE_DIR}" "${zlib_BINARY_DIR}")
set( WEB_ZLIB_TARGET WEB_ZLIB)

include_directories( SYSTEM ${EXPAT_INCLUDE_DIRS} ${ZLIB_INCLUDE_DIRS})
if( WIN32 AND WEB_EXPAT_STATIC)
   # MulleWebFoundation does not link EXPAT::EXPAT while compiling, so
   # FindEXPAT's XML_STATIC usage requirement does not reach its sources.
   add_compile_definitions( XML_STATIC)
endif()

FetchContent_Declare( MulleWebFoundation
   GIT_REPOSITORY https://github.com/MulleWeb/MulleWebFoundation.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleWebFoundation)
include_directories( SYSTEM "${MulleWebFoundation_SOURCE_DIR}/src")

# MulleCivetWeb embeds civetweb under src/civetweb, which is not checked in and
# is normally fetched by mulle-sde. Fetch it here and make it available before
# configuring MulleCivetWeb.
if( WIN32 AND MSVC)
   # MulleCivetWeb asks for winpthread on Windows, but with MSVC/clang-cl it
   # uses civetweb's native Win32 threading implementation. Point the unused
   # dependency at ws2_32, which is already required and present in the SDK.
   if( NOT WS2_32_LIBRARY)
      find_library( WS2_32_LIBRARY NAMES ws2_32)
      if( NOT WS2_32_LIBRARY)
         message( FATAL_ERROR "ws2_32 library not found in the Windows SDK")
      endif()
   endif()
   if( NOT WINPTHREAD_LIBRARY)
      set( WINPTHREAD_LIBRARY "${WS2_32_LIBRARY}" CACHE FILEPATH "satisfy MulleCivetWeb's Windows winpthread probe" FORCE)
   endif()
endif()

if( NOT DEFINED FETCHCONTENT_SOURCE_DIR_MULLECIVETWEB)
   set( _mullecivetweb_source "${FETCHCONTENT_BASE_DIR}/mullecivetweb-src")
   set( _civetweb_source "${FETCHCONTENT_BASE_DIR}/civetweb-1.17-src")
   file( MAKE_DIRECTORY "${FETCHCONTENT_BASE_DIR}")
   if( NOT EXISTS "${_mullecivetweb_source}/.git")
      execute_process( COMMAND git clone --depth 1 --branch "${DEPENDENCY_TAG}"
                               https://github.com/MulleWeb/MulleCivetWeb.git
                               "${_mullecivetweb_source}"
                       RESULT_VARIABLE _rval)
      if( _rval)
         message( FATAL_ERROR "git clone of MulleCivetWeb failed")
      endif()
   endif()
   if( NOT EXISTS "${_civetweb_source}/.git")
      execute_process( COMMAND git clone --depth 1 --branch v1.17
                               https://github.com/MulleWeb/civetweb.git
                               "${_civetweb_source}"
                       RESULT_VARIABLE _rval)
      if( _rval)
         message( FATAL_ERROR "git clone of civetweb failed")
      endif()
   endif()
   execute_process( COMMAND "${CMAKE_COMMAND}" -E copy_directory
                            "${_civetweb_source}"
                            "${_mullecivetweb_source}/src/civetweb"
                    RESULT_VARIABLE _rval)
   if( _rval)
      message( FATAL_ERROR "copying civetweb into MulleCivetWeb failed")
   endif()
   set( FETCHCONTENT_SOURCE_DIR_MULLECIVETWEB "${_mullecivetweb_source}" CACHE PATH "" FORCE)
endif()

FetchContent_Declare( MulleCivetWeb
   GIT_REPOSITORY https://github.com/MulleWeb/MulleCivetWeb.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleCivetWeb)
include_directories( SYSTEM "${MulleCivetWeb_SOURCE_DIR}/src")

FetchContent_Declare( MulleWebServer
   GIT_REPOSITORY https://github.com/MulleWeb/MulleWebServer.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleWebServer)
include_directories( SYSTEM "${MulleWebServer_SOURCE_DIR}/src")

FetchContent_Declare( MulleBashStringExpansion
   GIT_REPOSITORY https://github.com/MulleWeb/MulleBashStringExpansion.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleBashStringExpansion)
include_directories( SYSTEM "${MulleBashStringExpansion_SOURCE_DIR}/src")

FetchContent_Declare( MulleScion
   GIT_REPOSITORY https://github.com/MulleWeb/MulleScion.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleScion)
include_directories( SYSTEM "${MulleScion_SOURCE_DIR}/src")

FetchContent_Declare( MulleHoedown
   GIT_REPOSITORY https://github.com/MulleWeb/MulleHoedown.git
   GIT_TAG        "${DEPENDENCY_TAG}")
FetchContent_MakeAvailable( MulleHoedown)
include_directories( SYSTEM "${MulleHoedown_SOURCE_DIR}/src")

# The executable project itself.
set( CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
add_subdirectory( "${MULLE_SCION_SOURCE_DIR}" "${CMAKE_BINARY_DIR}/mulle-scion")
