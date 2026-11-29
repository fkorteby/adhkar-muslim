import 'package:adhkar_flutter/models/model.dart';

class ParentModel {
  final int id;
  final String name;
  bool isExpand;
  List<Model> models;

  ParentModel(
      {required this.id,
      required this.name,
      required this.models,
      this.isExpand = false});
}
