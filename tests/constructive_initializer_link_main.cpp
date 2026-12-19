int constructive_initializer_translation_unit_a();
int constructive_initializer_translation_unit_b();

int main() {
    return constructive_initializer_translation_unit_a() &&
                   constructive_initializer_translation_unit_b()
               ? 0
               : 1;
}
