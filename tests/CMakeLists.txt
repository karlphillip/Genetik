add_executable(genetik_arithmetic_tests strict_arithmetic.cpp)
target_link_libraries(genetik_arithmetic_tests PRIVATE genetik_lib)
add_test(NAME genetik_strict_arithmetic COMMAND genetik_arithmetic_tests)
set_tests_properties(genetik_strict_arithmetic PROPERTIES TIMEOUT 60)
add_executable(genetik_odd_sums_verifier_tests odd_sums_verifier.cpp)
target_link_libraries(genetik_odd_sums_verifier_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_odd_sums_verifier COMMAND genetik_odd_sums_verifier_tests)
add_executable(genetik_multivariate_tests multivariate.cpp)
target_link_libraries(genetik_multivariate_tests PRIVATE genetik_lib)
add_test(NAME genetik_multivariate_contracts COMMAND genetik_multivariate_tests ${CMAKE_CURRENT_BINARY_DIR}/multivariate-data)
set_tests_properties(genetik_multivariate_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_fitting_tests constant_fitting.cpp)
target_link_libraries(genetik_fitting_tests PRIVATE genetik_lib)
add_test(NAME genetik_fitting_contracts COMMAND genetik_fitting_tests)
set_tests_properties(genetik_fitting_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_coefficient_reconstruction_tests
    coefficient_reconstruction.cpp coefficient_reconstruction_peer.cpp)
target_link_libraries(genetik_coefficient_reconstruction_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_coefficient_reconstruction_contracts COMMAND genetik_coefficient_reconstruction_tests)
set_tests_properties(genetik_coefficient_reconstruction_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_guarded_coefficient_refinement_tests
    guarded_coefficient_refinement.cpp installed/guarded_coefficient_refinement_peer.cpp)
target_link_libraries(genetik_guarded_coefficient_refinement_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_guarded_coefficient_refinement_contracts COMMAND genetik_guarded_coefficient_refinement_tests)
set_tests_properties(genetik_guarded_coefficient_refinement_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_nonlinear_pair_tests nonlinear_pair_regression.cpp nonlinear_pair_peer.cpp)
target_link_libraries(genetik_nonlinear_pair_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_nonlinear_pair_contracts COMMAND genetik_nonlinear_pair_tests)
set_tests_properties(genetik_nonlinear_pair_contracts PROPERTIES TIMEOUT 900)
add_executable(genetik_nonlinear_composition_tests
    nonlinear_composition_regression.cpp nonlinear_composition_peer.cpp)
target_link_libraries(genetik_nonlinear_composition_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_nonlinear_composition_contracts
    COMMAND genetik_nonlinear_composition_tests contracts)
set_tests_properties(genetik_nonlinear_composition_contracts PROPERTIES TIMEOUT 180)
add_test(NAME genetik_nonlinear_composition_overlap
    COMMAND genetik_nonlinear_composition_tests concurrent
            ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/nonlinear_composition/141900100.tsv)
set_tests_properties(genetik_nonlinear_composition_overlap PROPERTIES TIMEOUT 180)
add_test(NAME genetik_nonlinear_composition_fixture_141900100
    COMMAND genetik_nonlinear_composition_tests fixture 948
            ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/nonlinear_composition/141900100.tsv)
add_test(NAME genetik_nonlinear_composition_fixture_141900201
    COMMAND genetik_nonlinear_composition_tests fixture 903
            ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/nonlinear_composition/141900201.tsv)
set_tests_properties(genetik_nonlinear_composition_fixture_141900100
    genetik_nonlinear_composition_fixture_141900201 PROPERTIES TIMEOUT 180)
add_executable(genetik_quadratic_polynomial_tests
    quadratic_polynomial_regression.cpp quadratic_polynomial_peer.cpp)
target_link_libraries(genetik_quadratic_polynomial_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_quadratic_polynomial_contracts COMMAND genetik_quadratic_polynomial_tests)
set_tests_properties(genetik_quadratic_polynomial_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_rank_aware_fitting_tests rank_aware_fitting.cpp)
target_link_libraries(genetik_rank_aware_fitting_tests PRIVATE genetik_lib)
add_test(NAME genetik_rank_aware_fitting_contracts COMMAND genetik_rank_aware_fitting_tests)
set_tests_properties(genetik_rank_aware_fitting_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_symbolic_tests symbolic_regression.cpp)
target_link_libraries(genetik_symbolic_tests PRIVATE genetik_lib)
add_test(NAME genetik_symbolic_contracts COMMAND genetik_symbolic_tests)
set_tests_properties(genetik_symbolic_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_final_refinement_tests final_refinement.cpp)
target_link_libraries(genetik_final_refinement_tests PRIVATE genetik_lib)
add_test(NAME genetik_final_refinement_contracts COMMAND genetik_final_refinement_tests)
set_tests_properties(genetik_final_refinement_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_objective_regression_tests mathematical_objectives.cpp)
target_link_libraries(genetik_objective_regression_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_objective_regression_contracts COMMAND genetik_objective_regression_tests)
set_tests_properties(genetik_objective_regression_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_minimum_description_length_tests minimum_description_length.cpp)
target_link_libraries(genetik_minimum_description_length_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_minimum_description_length_contracts COMMAND genetik_minimum_description_length_tests)
set_tests_properties(genetik_minimum_description_length_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_polynomial_bounds_tests polynomial_bounds.cpp)
target_link_libraries(genetik_polynomial_bounds_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_polynomial_bounds_contracts COMMAND genetik_polynomial_bounds_tests)
set_tests_properties(genetik_polynomial_bounds_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_conservation_discovery_tests conservation_discovery.cpp)
target_link_libraries(genetik_conservation_discovery_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_conservation_discovery_contracts COMMAND genetik_conservation_discovery_tests)
set_tests_properties(genetik_conservation_discovery_contracts PROPERTIES TIMEOUT 60)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_objectives_quickstart COMMAND genetik_objectives_quickstart)
    set_tests_properties(genetik_objectives_quickstart PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_selection_strategies_quickstart COMMAND genetik_selection_strategies_quickstart)
    set_tests_properties(genetik_selection_strategies_quickstart PROPERTIES TIMEOUT 60)
    add_test(NAME genetik_accuracy_constrained_selection_quickstart COMMAND genetik_accuracy_constrained_selection_quickstart)
    set_tests_properties(genetik_accuracy_constrained_selection_quickstart PROPERTIES TIMEOUT 60)
    add_test(NAME genetik_automatic_separable_quickstart
        COMMAND genetik_automatic_separable_quickstart)
    set_tests_properties(genetik_automatic_separable_quickstart PROPERTIES TIMEOUT 120)
endif()
add_executable(genetik_symbolic_selection_tests symbolic_selection.cpp)
target_link_libraries(genetik_symbolic_selection_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_symbolic_selection_contracts COMMAND genetik_symbolic_selection_tests)
set_tests_properties(genetik_symbolic_selection_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_accuracy_constrained_selection_tests accuracy_constrained_selection.cpp)
target_link_libraries(genetik_accuracy_constrained_selection_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_accuracy_constrained_selection_contracts COMMAND genetik_accuracy_constrained_selection_tests)
set_tests_properties(genetik_accuracy_constrained_selection_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_multi_component_template_tests multi_component_templates.cpp)
target_link_libraries(genetik_multi_component_template_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_multi_component_template_contracts COMMAND genetik_multi_component_template_tests)
set_tests_properties(genetik_multi_component_template_contracts PROPERTIES TIMEOUT 120)
add_executable(genetik_automatic_separable_tests automatic_separable_regression.cpp)
target_link_libraries(genetik_automatic_separable_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_automatic_separable_contracts COMMAND genetik_automatic_separable_tests)
set_tests_properties(genetik_automatic_separable_contracts PROPERTIES TIMEOUT 90)
add_executable(genetik_expression_tests expressions.cpp)
target_link_libraries(genetik_expression_tests PRIVATE genetik_lib)
add_test(NAME genetik_expression_contracts COMMAND genetik_expression_tests)
add_executable(genetik_expression_simplification_tests
    expression_simplification.cpp expression_simplification_peer.cpp)
target_link_libraries(genetik_expression_simplification_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_expression_simplification_contracts COMMAND genetik_expression_simplification_tests)
set_tests_properties(genetik_expression_simplification_contracts PROPERTIES TIMEOUT 30)
add_executable(genetik_user_defined_operator_tests user_defined_operators.cpp)
target_link_libraries(genetik_user_defined_operator_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_user_defined_operator_contracts COMMAND genetik_user_defined_operator_tests)
# Includes 20,001-level skew-tree stress; GCC ASan on this Jetson needs ~41 seconds.
set_tests_properties(genetik_expression_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_generation_tests generation.cpp)
target_link_libraries(genetik_generation_tests PRIVATE genetik_lib)
add_test(NAME genetik_fitness_publication COMMAND genetik_generation_tests)
set_tests_properties(genetik_fitness_publication PROPERTIES TIMEOUT 30)
add_executable(genetik_tests tests.cpp)
target_link_libraries(genetik_tests PRIVATE genetik_lib)
add_test(NAME genetik_contracts COMMAND genetik_tests)
set_tests_properties(genetik_contracts PROPERTIES TIMEOUT 30)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_constructive_recurrence_example COMMAND genetik_constructive_recurrence_demo)
    set_tests_properties(genetik_constructive_recurrence_example PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_regression_cli COMMAND ${CMAKE_COMMAND}
        -DGENERATOR=$<TARGET_FILE:genetik_multivariate_demo>
        -DSEARCH=$<TARGET_FILE:genetik_regression_search>
        -DWORKSPACE=${CMAKE_CURRENT_BINARY_DIR}/regression-cli
        -P ${CMAKE_CURRENT_SOURCE_DIR}/regression_cli.cmake)
    # Cadence CLI smoke uses 64/128 calls; full comparisons run outside CTest.
    set_tests_properties(genetik_regression_cli PROPERTIES TIMEOUT 60)
    add_test(NAME genetik_expression_example COMMAND genetik_expression_demo)
    set_tests_properties(genetik_expression_example PROPERTIES TIMEOUT 30
        PASS_REGULAR_EXPRESSION "Arithmetic invalidity at postfix node 3")
    add_test(NAME genetik_demo_bounded COMMAND genetik_demo 42 20)
    add_test(NAME genetik_demo_zero_budget COMMAND genetik_demo 42 0)
    set_tests_properties(genetik_demo_bounded PROPERTIES
        PASS_REGULAR_EXPRESSION "stopping_reason=generation_limit generations=20")
    set_tests_properties(genetik_demo_zero_budget PROPERTIES
        PASS_REGULAR_EXPRESSION "stopping_reason=generation_limit generations=0")
    add_test(NAME genetik_demo_invalid_argument COMMAND genetik_demo invalid)
    set_tests_properties(genetik_demo_invalid_argument PROPERTIES WILL_FAIL TRUE)
    set_tests_properties(genetik_demo_bounded genetik_demo_zero_budget
                        genetik_demo_invalid_argument PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_multi_component_templates_quickstart
        COMMAND genetik_multi_component_templates_quickstart)
    set_tests_properties(genetik_multi_component_templates_quickstart PROPERTIES TIMEOUT 120)
endif()
# Optional parameter-gradient nonlinear least squares contracts.
add_executable(genetik_advanced_regression_tests advanced_regression.cpp)
target_link_libraries(genetik_advanced_regression_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_advanced_regression_contracts COMMAND genetik_advanced_regression_tests)
set_tests_properties(genetik_advanced_regression_contracts PROPERTIES TIMEOUT 120)
add_executable(genetik_lm_rational_fit_regression_tests lm_rational_fit_regression.cpp)
target_link_libraries(genetik_lm_rational_fit_regression_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_lm_rational_fit_regression COMMAND genetik_lm_rational_fit_regression_tests)
set_tests_properties(genetik_lm_rational_fit_regression PROPERTIES TIMEOUT 60)
if(GENETIK_BUILD_EXACT_RATIONAL_TESTS)
    foreach(header BoundedBigInteger BoundedRational QuantizedConstraints)
        file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/optional_header_${header}.cpp "#include <${header}.hpp>\n")
        add_library(optional_header_${header} OBJECT ${CMAKE_CURRENT_BINARY_DIR}/optional_header_${header}.cpp)
        target_include_directories(optional_header_${header} PRIVATE ${GENETIK_EXACT_RATIONAL_BOOST_INCLUDE_DIR})
        target_link_libraries(optional_header_${header} PRIVATE Genetik::Genetik)
    endforeach()
    add_executable(genetik_s2_exact_constraint_tests s2_exact_constraints.cpp)
    target_include_directories(genetik_s2_exact_constraint_tests PRIVATE ${GENETIK_EXACT_RATIONAL_BOOST_INCLUDE_DIR})
    target_link_libraries(genetik_s2_exact_constraint_tests PRIVATE Genetik::Genetik)
    add_test(NAME genetik_s2_exact_constraint_contracts COMMAND genetik_s2_exact_constraint_tests)
    set_tests_properties(genetik_s2_exact_constraint_contracts PROPERTIES TIMEOUT 120)
endif()
# Each public header must compile as the first and only include.
foreach(header AutomaticSeparableRegression MultivariateRationalFunctionRegression MultiComponentTemplateRegression EquationArchive InformationCriteria MinimumDescriptionLength PolynomialBounds ConservationDiscovery ComplexSymbolicRegression ParameterDerivatives LevenbergMarquardt ScientificLevenbergMarquardt MixedExpression MixedRegression MixedIntegerCheckpoint DiscreteExpression DiscreteExpressionComponents DiscreteExpressionSpecification DiscreteExpressionDomainComparison DiscreteConditionalComposition DiscreteConditionalGrammarSynthesis DiscreteExpressionParsing DiscreteExpressionFormatting DiscreteRegression DiscreteVariation DiscreteSymbolicRegression DiscreteExpressionCheckpoint DiscreteRunCheckpoint IntegerRecurrence ConstructiveRecurrenceSynthesis SymbolicAlgebra PhysicalDimensions DimensionalRegression MathematicalConstraints ScalarMathematicsRun Version RunCheckpoint ScalarExpressionCheckpoint ExpressionFormatting IntegralExpression IntegralRegression DerivativeRegression ExpressionDerivative ScalarExpressionTemplate ScalarTemplateRegression ExpressionParsing TypedExpressionParsing TypedConstantFitting TypedVariation TypedSymbolicRegression TypedRegression TypedValue TypedExpression Execution Creature_i Creature Population_i Population GeneticAlgorithm_i GeneticAlgorithm RandomContext Fitness Expression ExpressionSimplification EvaluatedCandidate ScalarVariation Regression ExpressionVariation SymbolicRegression SymbolicSelection ConstantFitting RationalFunctionRegression RationalSymbolicRegression QuadraticPolynomialRegression CoefficientReconstruction CustomScalarOperator)
    file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/header_${header}.cpp "#include <${header}.hpp>\n")
    add_library(header_${header} OBJECT ${CMAKE_CURRENT_BINARY_DIR}/header_${header}.cpp)
    target_link_libraries(header_${header} PRIVATE genetik_lib)
endforeach()
add_executable(genetik_constructive_recurrence_tests constructive_recurrence_synthesis.cpp)
target_link_libraries(genetik_constructive_recurrence_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_constructive_recurrence_contracts COMMAND genetik_constructive_recurrence_tests)
set_tests_properties(genetik_constructive_recurrence_contracts PROPERTIES TIMEOUT 60)
add_test(NAME genetik_downstream COMMAND ${CMAKE_COMMAND}
    -DGENETIK_SOURCE=${PROJECT_SOURCE_DIR}
    -DDOWNSTREAM_BINARY=${CMAKE_CURRENT_BINARY_DIR}/downstream
    -DCXX_COMPILER=${CMAKE_CXX_COMPILER}
    -P ${CMAKE_CURRENT_SOURCE_DIR}/downstream.cmake)
set_tests_properties(genetik_downstream PROPERTIES TIMEOUT 60)

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    add_test(NAME genetik_expression_fp_policy COMMAND ${CMAKE_COMMAND}
        -DCXX_COMPILER=${CMAKE_CXX_COMPILER} -DGENETIK_SOURCE=${PROJECT_SOURCE_DIR}
        -P ${CMAKE_CURRENT_SOURCE_DIR}/fp_policy.cmake)
    set_tests_properties(genetik_expression_fp_policy PROPERTIES TIMEOUT 90)
endif()

# Application support headers also compile without accidental preceding includes.
foreach(header PrimeExactOptions PrimeExactSearch PrimeExactReport PrimeExactDisplay PrimeExactCheckpoint ResearchPaths ScalarTemplateData ExpressionTextFile RegressionData RegressionWorkflow MultivariateData StrictArithmeticData ExecutionOptions)
    file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/example_header_${header}.cpp "#include <${PROJECT_SOURCE_DIR}/examples/${header}.hpp>\n")
    add_library(example_header_${header} OBJECT ${CMAKE_CURRENT_BINARY_DIR}/example_header_${header}.cpp)
    target_link_libraries(example_header_${header} PRIVATE genetik_lib)
endforeach()

add_executable(genetik_prime_tests prime_regression.cpp)
target_link_libraries(genetik_prime_tests PRIVATE genetik_lib)
add_test(NAME genetik_prime_contracts COMMAND genetik_prime_tests ${CMAKE_CURRENT_BINARY_DIR}/prime-contract-data)
set_tests_properties(genetik_prime_contracts PROPERTIES TIMEOUT 60)
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/example_header_PrimeRegression.cpp "#include <${PROJECT_SOURCE_DIR}/examples/PrimeRegression.hpp>\n")
add_library(example_header_PrimeRegression OBJECT ${CMAKE_CURRENT_BINARY_DIR}/example_header_PrimeRegression.cpp)
target_link_libraries(example_header_PrimeRegression PRIVATE genetik_lib)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_prime_cli COMMAND ${CMAKE_COMMAND}
        -DPRIME=$<TARGET_FILE:genetik_prime_regression>
        -DSEARCH=$<TARGET_FILE:genetik_regression_search>
        -DWORKSPACE=${CMAKE_CURRENT_BINARY_DIR}/prime-cli
        -P ${CMAKE_CURRENT_SOURCE_DIR}/prime_cli.cmake)
    set_tests_properties(genetik_prime_cli PROPERTIES TIMEOUT 60)
endif()
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/header_ScopedTiming.cpp "#include <detail/ScopedTiming.hpp>\n")
add_library(header_ScopedTiming OBJECT ${CMAKE_CURRENT_BINARY_DIR}/header_ScopedTiming.cpp)
target_link_libraries(header_ScopedTiming PRIVATE genetik_lib)

add_executable(genetik_workspace_tests evaluation_workspace.cpp)
target_link_libraries(genetik_workspace_tests PRIVATE genetik_lib)
add_test(NAME genetik_workspace_contracts COMMAND genetik_workspace_tests)
set_tests_properties(genetik_workspace_contracts PROPERTIES TIMEOUT 30)
add_executable(genetik_research_paths_tests research_paths.cpp)
add_test(NAME genetik_research_paths COMMAND genetik_research_paths_tests)
if(GENETIK_BUILD_EXAMPLES AND GENETIK_RECORDED_REFERENCE)
    add_test(NAME genetik_evaluation_reference COMMAND ${CMAKE_COMMAND}
        -DEVIDENCE=$<TARGET_FILE:genetik_evaluation_workspace>
        -DACTUAL=${CMAKE_CURRENT_BINARY_DIR}/evaluation-reference.txt
        -DEXPECTED=${PROJECT_SOURCE_DIR}/docs/evaluation-results/accepted-reference.txt
        -P ${CMAKE_CURRENT_SOURCE_DIR}/evaluation_reference.cmake)
    set_tests_properties(genetik_evaluation_reference PROPERTIES TIMEOUT 60)
endif()

file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/example_header_EvaluationCorpus.cpp "#include <benchmarks/EvaluationCorpus.hpp>\n")
add_library(example_header_EvaluationCorpus OBJECT ${CMAKE_CURRENT_BINARY_DIR}/example_header_EvaluationCorpus.cpp)
target_include_directories(example_header_EvaluationCorpus PRIVATE ${PROJECT_SOURCE_DIR})
target_link_libraries(example_header_EvaluationCorpus PRIVATE genetik_lib)

# Python is development integration tooling only, never an installed dependency.
find_package(Python3 3.9 REQUIRED COMPONENTS Interpreter)
add_test(NAME genetik_performance_build_check_contracts
    COMMAND ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_performance_build_check.py)
set_tests_properties(genetik_performance_build_check_contracts PROPERTIES TIMEOUT 30)
add_test(NAME genetik_prime_successor_benchmark
    COMMAND ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_prime_successor_benchmark.py $<TARGET_FILE:genetik_prime_successor_native>)
set_tests_properties(genetik_prime_successor_benchmark PROPERTIES TIMEOUT 60)
add_executable(genetik_research_process_fixture research_process_fixture.cpp)
add_executable(genetik_rank_fallback_benchmark
    ${PROJECT_SOURCE_DIR}/research/rank_aware_lm_fallback_20261128/benchmark.cpp)
target_link_libraries(genetik_rank_fallback_benchmark PRIVATE Genetik::Genetik)
add_test(NAME genetik_rank_fallback_bounded_pipeline_contracts COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "GENETIK_RANK_FALLBACK_BENCHMARK=$<TARGET_FILE:genetik_rank_fallback_benchmark>"
    ${Python3_EXECUTABLE} -B
    ${PROJECT_SOURCE_DIR}/research/rank_aware_lm_fallback_20261128/admission-v4/test_bounded_pipeline.py)
set_tests_properties(genetik_rank_fallback_bounded_pipeline_contracts PROPERTIES TIMEOUT 60)
find_package(Threads REQUIRED)
add_executable(genetik_bounded_study_runner
    ${PROJECT_SOURCE_DIR}/research/bounded_program_regression_20261129/run_genetik_fallback.cpp)
target_link_libraries(genetik_bounded_study_runner PRIVATE Genetik::Genetik Threads::Threads)
add_test(NAME genetik_bounded_study_pipeline_contracts COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "GENETIK_RANK_FALLBACK_BENCHMARK=$<TARGET_FILE:genetik_bounded_study_runner>"
    ${Python3_EXECUTABLE} -B
    ${PROJECT_SOURCE_DIR}/research/bounded_program_regression_20261129/test_bounded_pipeline.py)
set_tests_properties(genetik_bounded_study_pipeline_contracts PROPERTIES TIMEOUT 90)
add_executable(genetik_fdi_runner ${PROJECT_SOURCE_DIR}/research/finite_domain_identifiability/runner.cpp)
target_link_libraries(genetik_fdi_runner PRIVATE Genetik::Genetik)
add_executable(genetik_fdi_selector_contract_tests
    ${PROJECT_SOURCE_DIR}/research/finite_domain_identifiability/tests/selector_contract.cpp)
target_link_libraries(genetik_fdi_selector_contract_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_fdi_selector_contracts COMMAND genetik_fdi_selector_contract_tests)
set_tests_properties(genetik_fdi_selector_contracts PROPERTIES TIMEOUT 30)
add_test(NAME genetik_research_execution_contracts COMMAND ${Python3_EXECUTABLE}
    ${PROJECT_SOURCE_DIR}/tests/test_research_execution.py)
set_tests_properties(genetik_research_execution_contracts PROPERTIES
    TIMEOUT 300
    ENVIRONMENT "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache;PYTHONDONTWRITEBYTECODE=1")
add_test(NAME genetik_research_program_execution_contracts COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache"
    "GENETIK_RESEARCH_CPP_FIXTURE=$<TARGET_FILE:genetik_research_process_fixture>"
    "GENETIK_RESEARCH_CPP_FIXTURE_SANITIZED=${GENETIK_SANITIZERS}"
    ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/test_research_program_execution.py)
set_tests_properties(genetik_research_program_execution_contracts PROPERTIES
    TIMEOUT 300
    ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1")
add_test(NAME genetik_bounded_process_nested_limits COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_bounded_process_nested_limits.py)
set_tests_properties(genetik_bounded_process_nested_limits PROPERTIES TIMEOUT 120)
add_test(NAME genetik_phase3a_runtime_verifier_failures COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_phase3a_runtime_verifier_failures.py)
set_tests_properties(genetik_phase3a_runtime_verifier_failures PROPERTIES TIMEOUT 120)
add_test(NAME genetik_research_pipeline_fail_fast COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_research_pipeline_fail_fast.py)
set_tests_properties(genetik_research_pipeline_fail_fast PROPERTIES TIMEOUT 30)
add_test(NAME genetik_phase3a_execution_hardening COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_phase3a_execution_hardening.py)
set_tests_properties(genetik_phase3a_execution_hardening PROPERTIES TIMEOUT 90)
add_test(NAME genetik_completed_synthetic_preflight_recovery COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_completed_synthetic_preflight_recovery.py)
set_tests_properties(genetik_completed_synthetic_preflight_recovery PROPERTIES TIMEOUT 90)
add_test(NAME genetik_durable_benchmark_successor COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_durable_benchmark_successor.py)
set_tests_properties(genetik_durable_benchmark_successor PROPERTIES TIMEOUT 90)
add_test(NAME genetik_charged_preflight_contracts COMMAND
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_charged_preflight.py)
set_tests_properties(genetik_charged_preflight_contracts PROPERTIES TIMEOUT 90)
add_test(NAME genetik_successor_campaign_admission_contracts COMMAND
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_successor_campaign_admission.py)
set_tests_properties(genetik_successor_campaign_admission_contracts PROPERTIES TIMEOUT 90)
add_test(NAME genetik_coordinator_supervisor_contracts COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_coordinator_supervisor.py)
set_tests_properties(genetik_coordinator_supervisor_contracts PROPERTIES TIMEOUT 30)
add_test(NAME genetik_bounded_interactive_session_contracts COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_bounded_interactive_session.py)
set_tests_properties(genetik_bounded_interactive_session_contracts PROPERTIES TIMEOUT 90)
add_test(NAME genetik_specification_revision_contracts COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/tests/test_specification_revision.py)
set_tests_properties(genetik_specification_revision_contracts PROPERTIES TIMEOUT 30)
add_test(NAME genetik_scientific_pipeline_preflight_contracts COMMAND ${Python3_EXECUTABLE}
    ${PROJECT_SOURCE_DIR}/tests/test_scientific_pipeline_preflight.py)
set_tests_properties(genetik_scientific_pipeline_preflight_contracts PROPERTIES
    TIMEOUT 120
    ENVIRONMENT "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache")
add_test(NAME genetik_fdi_runner_scorer_contracts COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/research/finite_domain_identifiability/tests/test_runner_scorer_contract.py)
set_tests_properties(genetik_fdi_runner_scorer_contracts PROPERTIES TIMEOUT 60)
add_test(NAME genetik_fdi_scorer_contracts COMMAND ${CMAKE_COMMAND} -E env
    "PYTHONDONTWRITEBYTECODE=1"
    "PYTHONPYCACHEPREFIX=${CMAKE_CURRENT_BINARY_DIR}/python-cache"
    ${Python3_EXECUTABLE} -B ${PROJECT_SOURCE_DIR}/research/finite_domain_identifiability/tests/test_scorer_contract.py)
set_tests_properties(genetik_fdi_scorer_contracts PROPERTIES TIMEOUT 60)
add_test(NAME genetik_installed_package COMMAND ${Python3_EXECUTABLE}
    ${CMAKE_CURRENT_SOURCE_DIR}/package_integration.py
    --source ${PROJECT_SOURCE_DIR}
    --workspace ${CMAKE_CURRENT_BINARY_DIR}/genetik-delivery-fixture
    --cmake ${CMAKE_COMMAND} --cxx ${CMAKE_CXX_COMPILER})
# This integration builds the complete installed quickstart suite in ordinary,
# relocated, and (when available) C++23 consumer configurations.
set_tests_properties(genetik_installed_package PROPERTIES TIMEOUT 1200)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_first_search_quickstart COMMAND genetik_first_search_quickstart)
    set_tests_properties(genetik_first_search_quickstart PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_scalar_quickstart COMMAND genetik_scalar_quickstart)
    add_test(NAME genetik_symbolic_quickstart COMMAND genetik_symbolic_quickstart)
    set_tests_properties(genetik_scalar_quickstart genetik_symbolic_quickstart PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_constructive_initializer_quickstart
        COMMAND genetik_constructive_initializer_quickstart)
    set_tests_properties(genetik_constructive_initializer_quickstart PROPERTIES TIMEOUT 120)
endif()

add_executable(genetik_oop_consumer oop_consumer/main.cpp)
target_link_libraries(genetik_oop_consumer PRIVATE Genetik::Genetik)
add_test(NAME genetik_oop_contracts COMMAND genetik_oop_consumer)
set_tests_properties(genetik_oop_contracts PROPERTIES TIMEOUT 30)

add_executable(genetik_concurrency_tests concurrency.cpp)
target_link_libraries(genetik_concurrency_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_concurrency_contracts COMMAND genetik_concurrency_tests)
set_tests_properties(genetik_concurrency_contracts PROPERTIES TIMEOUT 90)
add_test(NAME genetik_oop_parallel COMMAND genetik_oop_consumer --threads 3)
set_tests_properties(genetik_oop_parallel PROPERTIES TIMEOUT 30)

add_executable(genetik_multivariate_rational_tests multivariate_rational_regression.cpp)
target_link_libraries(genetik_multivariate_rational_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_multivariate_rational_contracts COMMAND genetik_multivariate_rational_tests)
set_tests_properties(genetik_multivariate_rational_contracts PROPERTIES TIMEOUT 120)
add_executable(genetik_multivariate_rational_domain_tests multivariate_rational_domain.cpp)
target_link_libraries(genetik_multivariate_rational_domain_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_multivariate_rational_domain_contracts COMMAND genetik_multivariate_rational_domain_tests)
set_tests_properties(genetik_multivariate_rational_domain_contracts PROPERTIES TIMEOUT 15)

add_executable(genetik_rational_function_tests rational_function_regression.cpp)
target_link_libraries(genetik_rational_function_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_rational_function_contracts COMMAND genetik_rational_function_tests)
set_tests_properties(genetik_rational_function_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_rational_symbolic_initialization_tests rational_symbolic_initialization.cpp)
target_link_libraries(genetik_rational_symbolic_initialization_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_rational_symbolic_initialization_contracts COMMAND genetik_rational_symbolic_initialization_tests)
set_tests_properties(genetik_rational_symbolic_initialization_contracts PROPERTIES TIMEOUT 60)
add_executable(genetik_constructive_initializer_tests constructive_initializer.cpp)
target_link_libraries(genetik_constructive_initializer_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_constructive_initializer_contracts COMMAND genetik_constructive_initializer_tests)
set_tests_properties(genetik_constructive_initializer_contracts PROPERTIES TIMEOUT 300)
add_executable(genetik_constructive_resource_limits_tests constructive_resource_limits.cpp)
target_link_libraries(genetik_constructive_resource_limits_tests PRIVATE Genetik::Genetik)
if(GENETIK_SANITIZERS OR GENETIK_THREAD_SANITIZER)
    add_test(NAME genetik_constructive_resource_limits
        COMMAND genetik_constructive_resource_limits_tests --sanitizer-smoke)
else()
    add_test(NAME genetik_constructive_resource_limits COMMAND genetik_constructive_resource_limits_tests)
endif()
set_tests_properties(genetik_constructive_resource_limits PROPERTIES TIMEOUT 120)
add_executable(genetik_constructive_initializer_multi_tu
    constructive_initializer_link_main.cpp
    constructive_initializer_link_a.cpp
    constructive_initializer_link_b.cpp)
target_link_libraries(genetik_constructive_initializer_multi_tu PRIVATE Genetik::Genetik)
add_test(NAME genetik_constructive_initializer_multi_translation_unit
    COMMAND genetik_constructive_initializer_multi_tu)
set_tests_properties(genetik_constructive_initializer_multi_translation_unit PROPERTIES TIMEOUT 120)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_rational_regression_quickstart COMMAND genetik_rational_regression_quickstart)
    set_tests_properties(genetik_rational_regression_quickstart PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_multivariate_rational_quickstart COMMAND genetik_multivariate_rational_quickstart)
    set_tests_properties(genetik_multivariate_rational_quickstart PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_quadratic_polynomial_quickstart COMMAND genetik_quadratic_polynomial_quickstart)
    set_tests_properties(genetik_quadratic_polynomial_quickstart PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_coefficient_reconstruction_quickstart COMMAND genetik_coefficient_reconstruction_quickstart)
    set_tests_properties(genetik_coefficient_reconstruction_quickstart PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_guarded_coefficient_refinement_quickstart COMMAND genetik_guarded_coefficient_refinement_quickstart)
    set_tests_properties(genetik_guarded_coefficient_refinement_quickstart PROPERTIES TIMEOUT 30)
    add_test(NAME genetik_nonlinear_pair_quickstart COMMAND genetik_nonlinear_pair_quickstart)
    set_tests_properties(genetik_nonlinear_pair_quickstart PROPERTIES TIMEOUT 90)
    add_test(NAME genetik_nonlinear_composition_quickstart
        COMMAND genetik_nonlinear_composition_quickstart)
    set_tests_properties(genetik_nonlinear_composition_quickstart PROPERTIES TIMEOUT 60)
    add_test(NAME genetik_expression_simplification_quickstart
        COMMAND genetik_expression_simplification_quickstart)
    set_tests_properties(genetik_expression_simplification_quickstart PROPERTIES TIMEOUT 30)
endif()
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_character_parallel COMMAND genetik_demo 42 3 --threads 3)
    set_tests_properties(genetik_character_parallel PROPERTIES TIMEOUT 30)
endif()

# Location-based hygiene; frozen data/evidence remains permitted.
add_test(NAME genetik_repository_hygiene COMMAND ${Python3_EXECUTABLE}
    ${PROJECT_SOURCE_DIR}/scripts/check_hygiene.py --source ${PROJECT_SOURCE_DIR} --self-test)
set_tests_properties(genetik_repository_hygiene PROPERTIES TIMEOUT 30)

add_executable(genetik_typed_tests typed.cpp)
target_link_libraries(genetik_typed_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_typed_contracts COMMAND genetik_typed_tests)
add_test(NAME genetik_typed_overlap COMMAND genetik_typed_tests --overlap)
set_tests_properties(genetik_typed_contracts genetik_typed_overlap PROPERTIES TIMEOUT 60)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_typed_example COMMAND genetik_typed_quickstart)
    set_tests_properties(genetik_typed_example PROPERTIES TIMEOUT 30)
endif()

add_executable(genetik_typed_regression_tests typed_regression.cpp)
target_link_libraries(genetik_typed_regression_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_typed_regression_contracts COMMAND genetik_typed_regression_tests)
# O0 + ASan stack-use-after-return bookkeeping is costly on native ARM64;
# keep all fixed numerical/operator fixtures and instrumentation, with a bounded allowance.
set_tests_properties(genetik_typed_regression_contracts PROPERTIES TIMEOUT 300)

add_executable(genetik_mixed_expression_tests mixed_expression.cpp)
target_link_libraries(genetik_mixed_expression_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_mixed_expression_contracts COMMAND genetik_mixed_expression_tests)
add_test(NAME genetik_mixed_expression_overlap COMMAND genetik_mixed_expression_tests --overlap)
set_tests_properties(genetik_mixed_expression_contracts PROPERTIES TIMEOUT 180)
set_tests_properties(genetik_mixed_expression_overlap PROPERTIES TIMEOUT 60)
add_executable(genetik_mixed_multitu_tests mixed_multitu_main.cpp mixed_multitu_factory.cpp)
target_link_libraries(genetik_mixed_multitu_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_mixed_multitu_contracts COMMAND genetik_mixed_multitu_tests)

add_test(NAME genetik_typed_preparation_overlap COMMAND genetik_typed_regression_tests --overlap)
set_tests_properties(genetik_typed_preparation_overlap PROPERTIES TIMEOUT 90)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_typed_search_quickstart COMMAND genetik_typed_search_quickstart --threads 2)
    set_tests_properties(genetik_typed_search_quickstart PROPERTIES TIMEOUT 60)
endif()
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_typed_regression_cli COMMAND ${CMAKE_COMMAND}
        -DSEARCH=$<TARGET_FILE:genetik_typed_regression> -DWORKSPACE=${CMAKE_CURRENT_BINARY_DIR}/typed-cli
        -P ${CMAKE_CURRENT_SOURCE_DIR}/typed_cli.cmake)
    set_tests_properties(genetik_typed_regression_cli PROPERTIES TIMEOUT 180)
endif()

add_executable(genetik_scientific_tests scientific.cpp)
target_link_libraries(genetik_scientific_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_scientific_contracts COMMAND genetik_scientific_tests)
set_tests_properties(genetik_scientific_contracts PROPERTIES TIMEOUT 180)
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/header_ScientificScalar.cpp "#include <detail/ScientificScalar.hpp>\n")
add_library(header_ScientificScalar OBJECT ${CMAKE_CURRENT_BINARY_DIR}/header_ScientificScalar.cpp)
target_link_libraries(header_ScientificScalar PRIVATE Genetik::Genetik)

add_executable(genetik_parsing_tests parsing.cpp)
target_link_libraries(genetik_parsing_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_parsing_contracts COMMAND genetik_parsing_tests)
add_test(NAME genetik_parsing_overlap COMMAND genetik_parsing_tests --overlap)
set_tests_properties(genetik_parsing_contracts genetik_parsing_overlap PROPERTIES TIMEOUT 60)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_parsing_quickstart COMMAND genetik_parsing_quickstart)
    add_test(NAME genetik_expression_file COMMAND ${CMAKE_COMMAND}
        -DEVALUATE=$<TARGET_FILE:genetik_regression_evaluate>
        -DWORKSPACE=${CMAKE_CURRENT_BINARY_DIR}/expression-file
        -P ${CMAKE_CURRENT_SOURCE_DIR}/expression_file.cmake)
    set_tests_properties(genetik_parsing_quickstart PROPERTIES TIMEOUT 30)
    set_tests_properties(genetik_expression_file PROPERTIES TIMEOUT 60)
endif()

add_executable(genetik_template_tests scalar_templates.cpp)
target_link_libraries(genetik_template_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_template_contracts COMMAND genetik_template_tests)
add_test(NAME genetik_template_overlap COMMAND genetik_template_tests --overlap)
set_tests_properties(genetik_template_contracts genetik_template_overlap PROPERTIES TIMEOUT 90)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_templates_quickstart COMMAND genetik_templates_quickstart --threads 2)
    add_test(NAME genetik_template_campaign_smoke COMMAND ${CMAKE_COMMAND}
        -DCAMPAIGN=$<TARGET_FILE:genetik_scalar_template_campaign>
        -DWORKSPACE=${CMAKE_CURRENT_BINARY_DIR}/template-campaign
        -P ${CMAKE_CURRENT_SOURCE_DIR}/template_cli.cmake)
    set_tests_properties(genetik_templates_quickstart PROPERTIES TIMEOUT 30)
    set_tests_properties(genetik_template_campaign_smoke PROPERTIES TIMEOUT 90)
endif()

add_executable(genetik_derivative_tests derivatives.cpp)
target_link_libraries(genetik_derivative_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_derivative_contracts COMMAND genetik_derivative_tests)
add_test(NAME genetik_derivative_overlap COMMAND genetik_derivative_tests --overlap)
set_tests_properties(genetik_derivative_contracts genetik_derivative_overlap PROPERTIES TIMEOUT 90)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_derivatives_quickstart COMMAND genetik_derivatives_quickstart)
    add_test(NAME genetik_smooth_operators_quickstart COMMAND genetik_smooth_operators_quickstart)
    set_tests_properties(genetik_derivatives_quickstart PROPERTIES TIMEOUT 30)
    set_tests_properties(genetik_smooth_operators_quickstart PROPERTIES TIMEOUT 30)
endif()

add_executable(genetik_derivative_regression_tests derivative_regression.cpp)
target_link_libraries(genetik_derivative_regression_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_derivative_regression_contracts COMMAND genetik_derivative_regression_tests)
add_test(NAME genetik_derivative_regression_overlap COMMAND genetik_derivative_regression_tests --overlap)
set_tests_properties(genetik_derivative_regression_contracts genetik_derivative_regression_overlap PROPERTIES TIMEOUT 90)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_derivative_regression_quickstart COMMAND genetik_derivative_regression_quickstart --threads 2)
    set_tests_properties(genetik_derivative_regression_quickstart PROPERTIES TIMEOUT 60)
endif()
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_derivative_regression_cli COMMAND ${CMAKE_COMMAND}
        -DCAMPAIGN=$<TARGET_FILE:genetik_derivative_regression_campaign>
        -DWORKSPACE=${CMAKE_CURRENT_BINARY_DIR}/derivative-regression-cli
        -P ${CMAKE_CURRENT_SOURCE_DIR}/derivative_regression_cli.cmake)
    set_tests_properties(genetik_derivative_regression_cli PROPERTIES TIMEOUT 60)
endif()

add_executable(genetik_integral_tests integrals.cpp)
target_link_libraries(genetik_integral_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_integral_contracts COMMAND genetik_integral_tests)
add_test(NAME genetik_integral_overlap COMMAND genetik_integral_tests --overlap)
set_tests_properties(genetik_integral_contracts genetik_integral_overlap PROPERTIES TIMEOUT 90)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_integrals_quickstart COMMAND genetik_integrals_quickstart --threads 2)
    add_test(NAME genetik_integral_cli COMMAND ${CMAKE_COMMAND}
        -DCAMPAIGN=$<TARGET_FILE:genetik_integral_campaign>
        -DWORKSPACE=${CMAKE_CURRENT_BINARY_DIR}/integral-cli
        -P ${CMAKE_CURRENT_SOURCE_DIR}/integral_cli.cmake)
    set_tests_properties(genetik_integrals_quickstart genetik_integral_cli PROPERTIES TIMEOUT 90)
endif()

add_executable(genetik_prime_exact_tests prime_exact.cpp)
target_link_libraries(genetik_prime_exact_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_prime_exact_contracts COMMAND genetik_prime_exact_tests)
add_test(NAME genetik_prime_exact_overlap COMMAND genetik_prime_exact_tests --overlap)
set_tests_properties(genetik_prime_exact_contracts genetik_prime_exact_overlap PROPERTIES TIMEOUT 90)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_prime_exact_cli COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/prime_exact_cli.py $<TARGET_FILE:genetik_prime_regression> ${CMAKE_CURRENT_BINARY_DIR}/prime-exact-cli)
    set_tests_properties(genetik_prime_exact_cli PROPERTIES TIMEOUT 180)
endif()

add_executable(genetik_checkpoint_tests run_checkpoint.cpp)
target_link_libraries(genetik_checkpoint_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_checkpoint_contracts COMMAND genetik_checkpoint_tests contracts ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-contracts/checkpoint-fixture)
add_test(NAME genetik_checkpoint_overlap COMMAND genetik_checkpoint_tests overlap ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-overlap/checkpoint-fixture)
add_test(NAME genetik_formatting_contracts COMMAND genetik_checkpoint_tests format ${CMAKE_CURRENT_BINARY_DIR}/formatting/checkpoint-fixture)
set_tests_properties(genetik_checkpoint_contracts genetik_checkpoint_overlap genetik_formatting_contracts PROPERTIES TIMEOUT 180)
add_test(NAME genetik_checkpoint_process COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/checkpoint_process.py $<TARGET_FILE:genetik_checkpoint_tests> ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-process/checkpoint-fixture)
set_tests_properties(genetik_checkpoint_process PROPERTIES TIMEOUT 240)

if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_checkpoint_quickstart COMMAND genetik_checkpoint_quickstart)
    set_tests_properties(genetik_checkpoint_quickstart PROPERTIES TIMEOUT 30)
endif()
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_checkpoint_cli COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/checkpoint_cli.py $<TARGET_FILE:genetik_prime_regression> ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-cli)
    set_tests_properties(genetik_checkpoint_cli PROPERTIES TIMEOUT 300)
endif()

add_executable(genetik_discrete_specification_tests discrete_specification.cpp)
target_link_libraries(genetik_discrete_specification_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_discrete_specification_contracts COMMAND genetik_discrete_specification_tests)
set_tests_properties(genetik_discrete_specification_contracts PROPERTIES TIMEOUT 30)
add_executable(genetik_discrete_conditional_composition_tests discrete_conditional_composition.cpp)
target_link_libraries(genetik_discrete_conditional_composition_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_discrete_conditional_composition_contracts
    COMMAND genetik_discrete_conditional_composition_tests)
set_tests_properties(genetik_discrete_conditional_composition_contracts PROPERTIES TIMEOUT 30)

add_executable(genetik_discrete_conditional_grammar_synthesis_tests
    discrete_conditional_grammar_synthesis.cpp)
target_link_libraries(genetik_discrete_conditional_grammar_synthesis_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_discrete_conditional_grammar_synthesis_contracts
    COMMAND genetik_discrete_conditional_grammar_synthesis_tests)
set_tests_properties(genetik_discrete_conditional_grammar_synthesis_contracts PROPERTIES TIMEOUT 180)

add_executable(genetik_discrete_components_tests discrete_expression_components.cpp)
target_link_libraries(genetik_discrete_components_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_discrete_components_contracts COMMAND genetik_discrete_components_tests)
set_tests_properties(genetik_discrete_components_contracts PROPERTIES TIMEOUT 30)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_discrete_components_quickstart COMMAND genetik_discrete_components_quickstart)
    set_tests_properties(genetik_discrete_components_quickstart PROPERTIES TIMEOUT 30)
endif()

add_executable(genetik_discrete_tests discrete.cpp)
target_link_libraries(genetik_discrete_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_discrete_contracts COMMAND genetik_discrete_tests ${CMAKE_CURRENT_SOURCE_DIR}/discrete-arithmetic.tsv)
add_test(NAME genetik_discrete_overlap COMMAND genetik_discrete_tests --overlap)
set_tests_properties(genetik_discrete_contracts genetik_discrete_overlap PROPERTIES TIMEOUT 120)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_discrete_quickstart COMMAND genetik_discrete_quickstart --threads 2)
    set_tests_properties(genetik_discrete_quickstart PROPERTIES TIMEOUT 60)
    add_test(NAME genetik_discrete_specification_quickstart COMMAND genetik_discrete_specification_quickstart)
    set_tests_properties(genetik_discrete_specification_quickstart PROPERTIES TIMEOUT 30)
endif()

add_executable(genetik_discrete_iteration_tests discrete_iteration.cpp)
target_link_libraries(genetik_discrete_iteration_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_discrete_iteration_contracts COMMAND genetik_discrete_iteration_tests ${CMAKE_CURRENT_BINARY_DIR}/iteration-contracts)
add_test(NAME genetik_discrete_iteration_overlap COMMAND genetik_discrete_iteration_tests ${CMAKE_CURRENT_BINARY_DIR}/iteration-overlap --overlap)
set_tests_properties(genetik_discrete_iteration_contracts genetik_discrete_iteration_overlap PROPERTIES TIMEOUT 180)
# The unchanged complete 1/2/4-worker 100-versus-40/load/100 fixture took
# 307.6s under ASan+UBSan on the Jetson. Preserve all assertions/instrumentation.
if(GENETIK_SANITIZERS)
    set_tests_properties(genetik_discrete_iteration_contracts PROPERTIES TIMEOUT 900)
endif()
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_discrete_iteration_quickstart COMMAND genetik_discrete_iteration_quickstart --threads 2)
    set_tests_properties(genetik_discrete_iteration_quickstart PROPERTIES TIMEOUT 60)
endif()

add_executable(genetik_discrete_prime_tests discrete_prime.cpp)
target_link_libraries(genetik_discrete_prime_tests PRIVATE Genetik::Genetik)
target_include_directories(genetik_discrete_prime_tests PRIVATE ${PROJECT_SOURCE_DIR})
add_test(NAME genetik_discrete_prime_contracts COMMAND genetik_discrete_prime_tests ${CMAKE_CURRENT_SOURCE_DIR}/discrete-primes.tsv ${CMAKE_CURRENT_BINARY_DIR}/discrete-prime)
add_test(NAME genetik_discrete_prime_overlap COMMAND genetik_discrete_prime_tests --overlap)
set_tests_properties(genetik_discrete_prime_contracts PROPERTIES TIMEOUT 600)
# Unchanged ASan+UBSan reference/continuation fixture completed in1484.5s
# including107.1s of recorded diagnostic pauses; keep all checks/instrumentation.
if(GENETIK_SANITIZERS)
    set_tests_properties(genetik_discrete_prime_contracts PROPERTIES TIMEOUT 3600)
endif()
set_tests_properties(genetik_discrete_prime_overlap PROPERTIES TIMEOUT 180)
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_discrete_prime_cli COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/discrete_prime_cli.py $<TARGET_FILE:genetik_discrete_prime_search> ${CMAKE_CURRENT_BINARY_DIR}/discrete-prime-cli)
    set_tests_properties(genetik_discrete_prime_cli PROPERTIES TIMEOUT 600)
endif()

add_executable(genetik_checkpoint_v03_writer compatibility/scalar.cpp)
target_compile_definitions(genetik_checkpoint_v03_writer PRIVATE GENETIK_V03_PRODUCER=1)
target_link_libraries(genetik_checkpoint_v03_writer PRIVATE Genetik::Genetik)
add_executable(genetik_checkpoint_compatibility_tests compatibility/scalar.cpp)
target_link_libraries(genetik_checkpoint_compatibility_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_checkpoint_compatibility COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/compatibility/run.py $<TARGET_FILE:genetik_checkpoint_v03_writer> $<TARGET_FILE:genetik_checkpoint_compatibility_tests> ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-compatibility)
set_tests_properties(genetik_checkpoint_compatibility PROPERTIES TIMEOUT 180)
add_executable(genetik_checkpoint_v04_writer compatibility/scalar_v04.cpp)
target_compile_definitions(genetik_checkpoint_v04_writer PRIVATE GENETIK_V04_PRODUCER=1)
target_link_libraries(genetik_checkpoint_v04_writer PRIVATE Genetik::Genetik)
add_executable(genetik_checkpoint_v04_compatibility_tests compatibility/scalar_v04.cpp)
target_link_libraries(genetik_checkpoint_v04_compatibility_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_checkpoint_v04_compatibility COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/compatibility/run.py $<TARGET_FILE:genetik_checkpoint_v04_writer> $<TARGET_FILE:genetik_checkpoint_v04_compatibility_tests> ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-v04-compatibility)
set_tests_properties(genetik_checkpoint_v04_compatibility PROPERTIES TIMEOUT 180)
add_executable(genetik_discrete_checkpoint_v04_writer compatibility/discrete_v04.cpp)
target_compile_definitions(genetik_discrete_checkpoint_v04_writer PRIVATE GENETIK_V04_PRODUCER=1)
target_link_libraries(genetik_discrete_checkpoint_v04_writer PRIVATE Genetik::Genetik)
add_executable(genetik_discrete_checkpoint_v04_compatibility_tests compatibility/discrete_v04.cpp)
target_link_libraries(genetik_discrete_checkpoint_v04_compatibility_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_discrete_checkpoint_v04_compatibility COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/compatibility/run.py $<TARGET_FILE:genetik_discrete_checkpoint_v04_writer> $<TARGET_FILE:genetik_discrete_checkpoint_v04_compatibility_tests> ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-v04-discrete-compatibility)
set_tests_properties(genetik_discrete_checkpoint_v04_compatibility PROPERTIES TIMEOUT 180)
add_executable(genetik_checkpoint_v05_writer compatibility/scalar_v05.cpp)
target_compile_definitions(genetik_checkpoint_v05_writer PRIVATE GENETIK_V05_PRODUCER=1)
target_link_libraries(genetik_checkpoint_v05_writer PRIVATE Genetik::Genetik)
add_executable(genetik_checkpoint_v05_compatibility_tests compatibility/scalar_v05.cpp)
target_link_libraries(genetik_checkpoint_v05_compatibility_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_checkpoint_v05_compatibility COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/compatibility/run.py $<TARGET_FILE:genetik_checkpoint_v05_writer> $<TARGET_FILE:genetik_checkpoint_v05_compatibility_tests> ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-v05-compatibility)
set_tests_properties(genetik_checkpoint_v05_compatibility PROPERTIES TIMEOUT 180)
add_executable(genetik_discrete_checkpoint_v05_writer compatibility/discrete_v05.cpp)
target_compile_definitions(genetik_discrete_checkpoint_v05_writer PRIVATE GENETIK_V05_PRODUCER=1)
target_link_libraries(genetik_discrete_checkpoint_v05_writer PRIVATE Genetik::Genetik)
add_executable(genetik_discrete_checkpoint_v05_compatibility_tests compatibility/discrete_v05.cpp)
target_link_libraries(genetik_discrete_checkpoint_v05_compatibility_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_discrete_checkpoint_v05_compatibility COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/compatibility/run.py $<TARGET_FILE:genetik_discrete_checkpoint_v05_writer> $<TARGET_FILE:genetik_discrete_checkpoint_v05_compatibility_tests> ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-v05-discrete-compatibility)
set_tests_properties(genetik_discrete_checkpoint_v05_compatibility PROPERTIES TIMEOUT 180)
add_executable(genetik_checkpoint_v06_writer compatibility/scalar_v06.cpp)
target_compile_definitions(genetik_checkpoint_v06_writer PRIVATE GENETIK_V06_PRODUCER=1)
target_link_libraries(genetik_checkpoint_v06_writer PRIVATE Genetik::Genetik)
add_executable(genetik_checkpoint_v06_compatibility_tests compatibility/scalar_v06.cpp)
target_link_libraries(genetik_checkpoint_v06_compatibility_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_checkpoint_v06_compatibility COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/compatibility/run.py $<TARGET_FILE:genetik_checkpoint_v06_writer> $<TARGET_FILE:genetik_checkpoint_v06_compatibility_tests> ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-v06-compatibility)
set_tests_properties(genetik_checkpoint_v06_compatibility PROPERTIES TIMEOUT 180)
add_executable(genetik_discrete_checkpoint_v06_writer compatibility/discrete_v06.cpp)
target_compile_definitions(genetik_discrete_checkpoint_v06_writer PRIVATE GENETIK_V06_PRODUCER=1)
target_link_libraries(genetik_discrete_checkpoint_v06_writer PRIVATE Genetik::Genetik)
add_executable(genetik_discrete_checkpoint_v06_compatibility_tests compatibility/discrete_v06.cpp)
target_link_libraries(genetik_discrete_checkpoint_v06_compatibility_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_discrete_checkpoint_v06_compatibility COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/compatibility/run.py $<TARGET_FILE:genetik_discrete_checkpoint_v06_writer> $<TARGET_FILE:genetik_discrete_checkpoint_v06_compatibility_tests> ${CMAKE_CURRENT_BINARY_DIR}/checkpoint-v06-discrete-compatibility)
set_tests_properties(genetik_discrete_checkpoint_v06_compatibility PROPERTIES TIMEOUT 180)

add_executable(genetik_python_native_reference python/native_reference.cpp)
target_include_directories(genetik_python_native_reference PRIVATE ${PROJECT_SOURCE_DIR}/python)
target_link_libraries(genetik_python_native_reference PRIVATE Genetik::Genetik)

add_executable(genetik_d5_iteration_tests d5_iteration_discovery.cpp)
target_link_libraries(genetik_d5_iteration_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_d5_iteration_contracts COMMAND genetik_d5_iteration_tests)
add_test(NAME genetik_d5_iteration_overlap COMMAND genetik_d5_iteration_tests --overlap)
set_tests_properties(genetik_d5_iteration_contracts genetik_d5_iteration_overlap PROPERTIES TIMEOUT 600)
add_executable(genetik_d5_integer_tests d5_integer.cpp)
target_link_libraries(genetik_d5_integer_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_d5_integer_contracts COMMAND genetik_d5_integer_tests ${CMAKE_CURRENT_SOURCE_DIR}/d5-integer-references.tsv)
set_tests_properties(genetik_d5_integer_contracts PROPERTIES TIMEOUT 180)
add_executable(genetik_d5_recurrence_tests d5_recurrence.cpp)
target_link_libraries(genetik_d5_recurrence_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_d5_recurrence_contracts COMMAND genetik_d5_recurrence_tests)
add_test(NAME genetik_d5_recurrence_overlap COMMAND genetik_d5_recurrence_tests --overlap)
set_tests_properties(genetik_d5_recurrence_contracts genetik_d5_recurrence_overlap PROPERTIES TIMEOUT 600)
add_executable(genetik_d5_scientific_tests d5_scientific.cpp)
target_link_libraries(genetik_d5_scientific_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_d5_scientific_contracts COMMAND genetik_d5_scientific_tests ${CMAKE_CURRENT_SOURCE_DIR}/d5-scientific-references.tsv)
add_test(NAME genetik_d5_scientific_overlap COMMAND genetik_d5_scientific_tests overlap --overlap)
set_tests_properties(genetik_d5_scientific_contracts genetik_d5_scientific_overlap PROPERTIES TIMEOUT 300)

add_executable(genetik_d5_symbolic_tests d5_symbolic.cpp)
target_link_libraries(genetik_d5_symbolic_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_d5_symbolic_contracts COMMAND genetik_d5_symbolic_tests)
add_test(NAME genetik_d5_symbolic_overlap COMMAND genetik_d5_symbolic_tests --overlap)
set_tests_properties(genetik_d5_symbolic_contracts genetik_d5_symbolic_overlap PROPERTIES TIMEOUT 300)

add_executable(genetik_d5_dimension_tests d5_dimensions.cpp)
target_link_libraries(genetik_d5_dimension_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_d5_dimension_contracts COMMAND genetik_d5_dimension_tests)
add_test(NAME genetik_d5_dimension_overlap COMMAND genetik_d5_dimension_tests --overlap)
set_tests_properties(genetik_d5_dimension_contracts genetik_d5_dimension_overlap PROPERTIES TIMEOUT 600)
if(GENETIK_SANITIZERS OR GENETIK_THREAD_SANITIZER)
    # Unchanged ASan+UBSan fixture:889.17s; the initial600s cap interrupted it.
    # Keep all dimensional generation/fitting and1/2/4-worker continuation work.
    set_tests_properties(genetik_d5_dimension_contracts PROPERTIES TIMEOUT 1800)
endif()

if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_advanced_mathematics_quickstart COMMAND genetik_advanced_mathematics_quickstart --threads 2)
    set_tests_properties(genetik_advanced_mathematics_quickstart PROPERTIES TIMEOUT 120)
endif()

foreach(header AdvancedInteger ScalarOperators)
    file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/header_${header}.cpp "#include <detail/${header}.hpp>\n")
    add_library(header_${header} OBJECT ${CMAKE_CURRENT_BINARY_DIR}/header_${header}.cpp)
    target_link_libraries(header_${header} PRIVATE Genetik::Genetik)
endforeach()

foreach(header ObservedDifferentialSystem ComplexExpressionParsing ScientificWork ExpressionSecondDerivative ScientificEquationSystem BoundedTensor ComplexExpression AdvancedLinearAlgebra FiniteStatistics ScientificRegression)
    file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/header_${header}.cpp "#include <${header}.hpp>\n")
    add_library(header_${header} OBJECT ${CMAKE_CURRENT_BINARY_DIR}/header_${header}.cpp)
    target_link_libraries(header_${header} PRIVATE Genetik::Genetik)
endforeach()
add_executable(genetik_d6_tests d6_science.cpp)
target_link_libraries(genetik_d6_tests PRIVATE Genetik::Genetik)
if(GENETIK_SCIENTIFIC_NUMERICS)
    target_link_libraries(genetik_d6_tests PRIVATE Genetik::ScientificNumerics)
endif()
add_test(NAME genetik_d6_scientific_contracts COMMAND genetik_d6_tests ${CMAKE_CURRENT_SOURCE_DIR}/d6-scientific-references.tsv)
add_test(NAME genetik_d6_continuation COMMAND genetik_d6_tests continuation)
add_test(NAME genetik_d6_overlap COMMAND genetik_d6_tests overlap)
set_tests_properties(genetik_d6_scientific_contracts genetik_d6_continuation genetik_d6_overlap PROPERTIES TIMEOUT 600 ENVIRONMENT "OPENBLAS_NUM_THREADS=1;OMP_NUM_THREADS=1")

if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_scientific_discovery_quickstart COMMAND genetik_scientific_discovery_quickstart)
    set_tests_properties(genetik_scientific_discovery_quickstart PROPERTIES TIMEOUT 60 ENVIRONMENT "OPENBLAS_NUM_THREADS=1;OMP_NUM_THREADS=1")
endif()

# This opt-in fixture requires locally installed LP64 LAPACK. Base package tests
# remain dependency-free; qualification enables this optional component explicitly.
if(GENETIK_SCIENTIFIC_NUMERICS)
    add_test(NAME genetik_d6_optional_package COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/d6_optional_package.py --source ${PROJECT_SOURCE_DIR} --workspace ${CMAKE_CURRENT_BINARY_DIR}/d6-optional-fixture --cmake ${CMAKE_COMMAND})
    set_tests_properties(genetik_d6_optional_package PROPERTIES TIMEOUT 600)
endif()
if(GENETIK_BUILD_EXAMPLES)
    add_test(NAME genetik_d6_budget_cli COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/d6_budget_cli.py $<TARGET_FILE:genetik_d6_scientific_benchmarks> ${CMAKE_CURRENT_BINARY_DIR}/d6-budget-cli)
    set_tests_properties(genetik_d6_budget_cli PROPERTIES TIMEOUT 180)
    add_test(NAME genetik_scientific_benchmark_preflight_contracts COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/scientific_benchmark_preflight.py $<TARGET_FILE:genetik_scientific_benchmark_preflight> ${PROJECT_SOURCE_DIR})
    set_tests_properties(genetik_scientific_benchmark_preflight_contracts PROPERTIES TIMEOUT 30)
endif()

# Optional output-only training accuracy/complexity archive contracts.
add_executable(genetik_equation_archive_tests equation_archive.cpp)
target_link_libraries(genetik_equation_archive_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_equation_archive_contracts COMMAND genetik_equation_archive_tests)
set_tests_properties(genetik_equation_archive_contracts PROPERTIES TIMEOUT 30)

add_executable(genetik_post_search_combination_tests post_search_linear_combination.cpp)
target_link_libraries(genetik_post_search_combination_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_post_search_combination_contracts COMMAND genetik_post_search_combination_tests)
set_tests_properties(genetik_post_search_combination_contracts PROPERTIES TIMEOUT 60)

add_executable(genetik_smooth_operator_tests smooth_operators.cpp)
target_link_libraries(genetik_smooth_operator_tests PRIVATE Genetik::Genetik)
add_test(NAME genetik_smooth_operator_contracts COMMAND genetik_smooth_operator_tests)
set_tests_properties(genetik_smooth_operator_contracts PROPERTIES TIMEOUT 30)

# CTest labels are explicit metadata, independent of test naming conventions.
# The metadata table also accepts registrations hidden by optional build features.
get_property(genetik_registered_tests DIRECTORY PROPERTY TESTS)
file(STRINGS "${CMAKE_CURRENT_LIST_DIR}/CTestCategories.txt" genetik_test_categories)
set(genetik_valid_test_labels unit integration numerical compatibility smoke scientific)
set(genetik_categorized_tests)
foreach(category_entry IN LISTS genetik_test_categories)
    if(category_entry STREQUAL "" OR category_entry MATCHES "^#")
        continue()
    endif()

    string(REPLACE "|" ";" category_fields "${category_entry}")
    list(LENGTH category_fields category_field_count)
    if(NOT category_field_count EQUAL 2)
        message(FATAL_ERROR "Malformed CTest category entry: ${category_entry}")
    endif()
    list(GET category_fields 0 test_name)
    list(GET category_fields 1 labels_csv)
    if(labels_csv STREQUAL "")
        message(FATAL_ERROR "CTest category entry for ${test_name} has no labels")
    endif()
    string(REPLACE "," ";" test_labels "${labels_csv}")
    foreach(test_label IN LISTS test_labels)
        list(FIND genetik_valid_test_labels "${test_label}" valid_label_index)
        if(valid_label_index EQUAL -1)
            message(FATAL_ERROR "Unknown CTest category '${test_label}' for ${test_name}")
        endif()
    endforeach()

    list(FIND genetik_registered_tests "${test_name}" registered_index)
    if(NOT registered_index EQUAL -1)
        list(FIND genetik_categorized_tests "${test_name}" categorized_index)
        if(NOT categorized_index EQUAL -1)
            message(FATAL_ERROR "Duplicate CTest category entry for ${test_name}")
        endif()
        set_tests_properties(${test_name} PROPERTIES LABELS "${test_labels}")
        list(APPEND genetik_categorized_tests "${test_name}")
    endif()
endforeach()

foreach(test_name IN LISTS genetik_registered_tests)
    list(FIND genetik_categorized_tests "${test_name}" categorized_index)
    if(categorized_index EQUAL -1)
        message(FATAL_ERROR "CTest test ${test_name} has no explicit category metadata")
    endif()
endforeach()
